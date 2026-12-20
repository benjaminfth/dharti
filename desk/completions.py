"""Two-step work completion submission, confirmation, and WhatsApp notifications."""
import os
import json
import urllib.error
import urllib.request

from django.db import transaction
from django.utils import timezone
from django.utils.timezone import now

from field.forms import FinishForm, QuoteForm
from field.models import Job
from field.queries import assigned_jobs
from shared.commands import check_version, execute
from shared.errors import Problem
from shared.permissions import require_role
from .booking import complete as booking_complete, transition
from .models import CompletionConfirmation, Farmer, Notice

ROLE_LABELS = {"F": "Operator", "D": "Dispatcher", "O": "Owner", "Farmer": "Farmer"}


def send_whatsapp_notice(notice_id):
    """Send a completion Notice via Meta WhatsApp Cloud API outside the DB lock."""
    notice = Notice.objects.filter(pk=notice_id).first()
    if not notice or notice.state not in ("pending", "failed"):
        return False
    token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    phone_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    version = os.getenv("WHATSAPP_API_VERSION", "v22.0").strip()
    if not token or not phone_id:
        notice.state = "failed"
        notice.save(update_fields=["state"])
        return False
    recipient = "".join(ch for ch in notice.recipient if ch.isdigit())
    url = f"https://graph.facebook.com/{version}/{phone_id}/messages"
    body = json.dumps({
        "messaging_product": "whatsapp",
        "to": recipient,
        "type": "text",
        "text": {"body": notice.body},
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        messages = data.get("messages") or []
        sid = messages[0].get("id") if messages else None
        notice.state = "sent"
        notice.sent = timezone.now()
        if sid and not Notice.objects.exclude(pk=notice.pk).filter(sid=sid).exists():
            notice.sid = sid
        notice.save(update_fields=["state", "sent", "sid"])
        return True
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        notice.state = "failed"
        notice.save(update_fields=["state"])
        return False


def submit_completion(*, actor_id, job_id, token, data, files):
    """Step 1 (Operator): validate end meter + photo, move request to pending_confirmation."""
    form = FinishForm(data, files=files, initial=None)
    evidence = form.validated()
    measurements = {name: data[name] for name in ("final", "idle", "acres")}

    def scope(actor):
        return assigned_jobs(actor).defer("photo").filter(pk=job_id).first()

    def apply(actor, visit):
        if visit.state != "running" or visit.request.state != "running":
            raise Problem(409, "already_closed", "Visit is no longer running.")
        readings = QuoteForm(measurements, initial=visit.initial).validated()
        machine = visit.machine
        if readings["final"] < machine.meter:
            raise Problem(
                422,
                "invalid_measurement",
                "Check the final reading.",
                {"final": "Reading is below the machine meter."},
            )
        submitted_at = now()
        visit.end = visit.assent = submitted_at
        visit.final = readings["final"]
        visit.idle = readings["idle"]
        visit.acres = readings["acres"]
        visit.photo = evidence["photo"]
        visit.state = "signed"
        visit.save(update_fields=["end", "assent", "final", "idle", "acres", "photo", "state"])
        prev_meter = machine.meter
        machine.meter = visit.final
        machine.save(update_fields=["meter"])
        from field.fleet_services import record_meter_log
        record_meter_log(
            machine=machine, previous=prev_meter, new=visit.final,
            source="job", actor=actor, job=visit, reason=f"Job #{visit.pk} submitted",
        )

        CompletionConfirmation.objects.create(
            request=visit.request,
            job_id=visit.pk,
            image_ref=f"db://field.job/{visit.pk}/photo",
            final_meter=readings["final"],
            idle_hours=readings["idle"],
            acres=readings["acres"],
            submitted_by=actor,
            submitted_at=submitted_at,
            status="pending_confirmation",
        )
        transition(visit.request, "pending_confirmation")
        return visit.pk, "pending_confirmation"

    return execute(
        actor_id=actor_id,
        roles="F",
        token=token,
        action="submit_completion",
        subject=f"job:{job_id}",
        payload={**measurements, "assent": True, "photo_digest": form.photo_digest},
        scope=scope,
        apply=apply,
    )


def _confirm_role_label(actor):
    if actor.groups.filter(name="O").exists():
        return "Owner"
    if actor.groups.filter(name="D").exists():
        return "Dispatcher"
    if actor.groups.filter(name="Farmer").exists():
        return "Farmer"
    raise Problem(403, "forbidden", "Not authorized to confirm completion.")


def confirm_completion(*, actor, confirmation_id, token, version=None):
    """Step 2 (Farmer / Owner / Dispatcher): confirm work, complete request, bill, notify."""
    role_label = _confirm_role_label(actor)
    roles = {"Farmer", "D", "O"}
    notice_to_send = {}

    def scope(current_actor):
        qs = CompletionConfirmation.objects.select_related("request__farmer")
        if role_label == "Farmer":
            return qs.filter(pk=confirmation_id, request__farmer__user=current_actor).first()
        return qs.filter(pk=confirmation_id).first()

    def apply(current_actor, record):
        if version is not None:
            check_version(record, version)
        if record.status != "pending_confirmation" or record.request.state != "pending_confirmation":
            raise Problem(409, "already_closed", "This request has already been confirmed.")
        confirmed_at = now()
        record.status = "confirmed"
        record.confirmed_by = current_actor
        record.confirmed_role = role_label
        record.confirmed_at = confirmed_at
        record.version += 1

        job = Job.objects.select_related("request", "machine__resource").defer("photo").get(pk=record.job_id)
        booking_complete(record.request)
        job.request = record.request

        from ledger.posting import post_work
        post_work(job)

        local_dt = timezone.localtime(confirmed_at)
        body = (
            f"Dharti: Request #{record.request_id} is now Completed "
            f"(confirmed on {local_dt:%d %b %Y, %I:%M %p} IST by {role_label}). "
            f"Final meter: {record.final_meter:g} h. Thank you!"
        )
        notice, _ = Notice.objects.get_or_create(
            key=f"completion:{record.request_id}",
            defaults={
                "request": record.request,
                "recipient": record.request.phone,
                "kind": "completion",
                "body": body,
                "state": "pending",
            },
        )
        record.notice = notice
        record.save(
            update_fields=[
                "status", "confirmed_by", "confirmed_role", "confirmed_at", "notice", "version",
            ]
        )
        notice_to_send["id"] = notice.pk
        return record.pk, "confirmed"

    result = execute(
        actor_id=actor.pk,
        roles=roles,
        token=token,
        action="confirm_completion",
        subject=f"completion:{confirmation_id}",
        payload={"version": version} if version is not None else {},
        scope=scope,
        apply=apply,
    )
    if notice_to_send.get("id"):
        transaction.on_commit(lambda nid=notice_to_send["id"]: send_whatsapp_notice(nid))
    return result


def retry_completion_notice(*, actor_id, confirmation_id):
    """Retry a failed or pending completion WhatsApp notification without changing request state."""
    record = CompletionConfirmation.objects.select_related("notice").filter(pk=confirmation_id).first()
    if not record or not record.notice_id:
        raise Problem(404, "not_found", "Notification not found.")
    if record.notice.state not in ("failed", "pending"):
        raise Problem(409, "already_closed", "Notification has already been sent.")
    ok = send_whatsapp_notice(record.notice_id)
    record.notice.refresh_from_db()
    return {"id": record.pk, "notice_state": record.notice.state, "sent": ok}


def list_completions(*, status_filter="", query=""):
    qs = CompletionConfirmation.objects.select_related(
        "request__farmer", "request__plot__village", "submitted_by", "confirmed_by", "notice",
    ).order_by("-submitted_at", "-pk")
    all_rows = list(qs)
    counts = {
        "pending": sum(1 for r in all_rows if r.status == "pending_confirmation"),
        "confirmed": sum(1 for r in all_rows if r.status == "confirmed"),
        "failed_notices": sum(1 for r in all_rows if r.notice_id and r.notice.state == "failed"),
    }
    term = (query or "").strip().lower()
    rows = []
    for r in all_rows:
        if status_filter == "pending_confirmation" and r.status != "pending_confirmation":
            continue
        if status_filter == "confirmed" and r.status != "confirmed":
            continue
        if term:
            hay = " ".join([
                f"#{r.request_id}",
                r.request.farmer.name if r.request.farmer_id else "",
                r.submitted_by.username,
                r.confirmed_role,
                r.request.service or "",
            ]).lower()
            if term not in hay:
                continue
        rows.append(r)
    return {"counts": counts, "rows": rows, "status_filter": status_filter, "q": query}


def proof_for_actor(actor, confirmation_id):
    qs = CompletionConfirmation.objects.select_related("request__farmer")
    if actor.groups.filter(name__in=("D", "O")).exists():
        record = qs.filter(pk=confirmation_id).first()
    elif actor.groups.filter(name="Farmer").exists():
        record = qs.filter(pk=confirmation_id, request__farmer__user=actor).first()
    else:
        raise Problem(403, "forbidden", "Access denied.")
    if not record:
        return None
    job = Job.objects.only("photo").filter(pk=record.job_id).first()
    return bytes(job.photo) if job and job.photo else None
