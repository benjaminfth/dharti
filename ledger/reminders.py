"""WhatsApp payment reminder composition, deduplication, history and automated scheduling.

Reuses desk.models.Notice as the single transport queue (no duplicate messaging provider).
Respects farmer preferred language (English/Hindi), recalculates outstanding balances under
the write gate, and never marks a message delivered merely because it was queued.
"""
import re
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.db.models import Q
from django.utils import timezone

from desk.catalog import business
from desk.models import Farmer, Notice, Village, WhatsAppEvent
from shared.commands import execute
from shared.errors import Problem

from .khata import ZERO, fmt, get_invoices, get_reminder_policy, invoice_number, q2
from .models import Charge, ReminderLog, ReminderPolicy

PHONE_RE = re.compile(r"^\+?[1-9][0-9]{9,14}$")

NOTICE_TO_REMINDER_STATUS = {
    "pending": "pending",
    "sending": "submitted",
    "queued": "submitted",
    "sent": "sent",
    "delivered": "delivered",
    "read": "delivered",
    "failed": "failed",
    "uncertain": "submitted",
    "suppressed": "skipped",
}


def format_inr_plain(amount):
    value = q2(amount)
    whole, paise = f"{value:.2f}".split(".")
    if len(whole) > 3:
        last = whole[-3:]
        rest = whole[:-3]
        parts = []
        while rest:
            parts.append(rest[-2:])
            rest = rest[:-2]
        grouped = ",".join(reversed(parts)) + "," + last
    else:
        grouped = whole
    return f"₹{grouped}" if paise == "00" else f"₹{grouped}.{paise}"


def normalize_contact(phone):
    raw = (phone or "").strip().replace(" ", "").replace("-", "")
    if re.fullmatch(r"[0-9]{10}", raw):
        raw = "+91" + raw
    if not PHONE_RE.fullmatch(raw):
        return None
    return raw if raw.startswith("+") else "+" + raw


def is_opted_out(phone):
    digits = (phone or "").lstrip("+")
    if not digits:
        return True
    latest_pref = (
        WhatsAppEvent.objects.filter(
            kind="incoming",
            payload__from__in=[digits, "+" + digits],
            payload__body__iregex=r"^\s*(stop|unsubscribe|start)\s*$",
        )
        .order_by("-pk")
        .first()
    )
    if latest_pref and latest_pref.payload.get("body", "").strip().lower() != "start":
        return True
    return False


def format_reminder_message(*, farmer_name, amount, language, invoice_refs=(), due_date=None, payment_link=""):
    office = business()
    brand = office.name or "Dharti Agri Rentals"
    contact = f" ({office.phone})" if office.phone else ""
    money = format_inr_plain(amount)
    refs_str = ", ".join(invoice_refs)
    if language == "hi":
        msg = f"नमस्ते {farmer_name} जी, धरती एग्री रेंटल्स में आपका {money} का भुगतान बाकी है।"
        if refs_str:
            msg += f" बिल संदर्भ: {refs_str}।"
        if due_date:
            msg += f" अंतिम तिथि: {due_date.strftime('%d/%m/%Y')}।"
        msg += " कृपया बकाया राशि का भुगतान करें।"
        if payment_link:
            msg += f" भुगतान लिंक: {payment_link}"
        if office.phone:
            msg += f" सहायता संपर्क: {office.phone}।"
        msg += " धन्यवाद।"
        return msg
    msg = f"Hello {farmer_name}, your payment of {money} is outstanding with {brand}."
    if refs_str:
        msg += f" Invoice(s): {refs_str}."
    if due_date:
        msg += f" Due date: {due_date.strftime('%d %b %Y')}."
    msg += " Please pay via Cash, UPI, or the farmer portal."
    if payment_link:
        msg += f" Pay online: {payment_link}"
    if contact:
        msg += f" Contact:{contact}."
    msg += " Thank you."
    return msg


def _resolve_language(farmer, override=None, policy=None):
    if override in ("en", "hi"):
        return override
    if policy and policy.preferred_language in ("en", "hi"):
        return policy.preferred_language
    return "hi" if farmer.language == "hi" else "en"


def _check_recent_duplicate(farmer, charge_id, policy):
    cutoff = timezone.now() - timedelta(hours=policy.min_interval_hours)
    qs = ReminderLog.objects.filter(
        farmer=farmer,
        status__in=("pending", "submitted", "sent", "delivered"),
        created_at__gte=cutoff,
    )
    if charge_id is not None:
        qs = qs.filter(charge_id=charge_id)
    else:
        qs = qs.filter(charge__isnull=True)
    return qs.exists()


def _attempt_count(farmer, charge_id):
    qs = ReminderLog.objects.filter(farmer=farmer, status__in=("pending", "submitted", "sent", "delivered", "failed"))
    if charge_id is not None:
        return qs.filter(charge_id=charge_id).count()
    return qs.filter(charge__isnull=True).count()


def _enqueue_and_log(
    *,
    farmer,
    charge,
    invoices,
    outstanding,
    reminder_type,
    source,
    actor,
    language,
    idempotency_key,
    policy_stage="",
    base_url="",
    force_skip_reason="",
):
    existing = ReminderLog.objects.filter(idempotency_key=idempotency_key).first()
    if existing:
        return existing, False

    refs = [inv["invoice_number"] for inv in invoices]
    due_dates = [inv["due_date"] for inv in invoices if inv["due_date"]]
    earliest_due = min(due_dates) if due_dates else None
    link = f"{base_url.rstrip('/')}/farmer/bills/{charge.pk}/pay/" if (base_url and charge) else (
        f"{base_url.rstrip('/')}/farmer/bills/" if base_url else ""
    )
    template_ref = f"khata_reminder_{language}_v1"
    body = format_reminder_message(
        farmer_name=farmer.name,
        amount=outstanding,
        language=language,
        invoice_refs=refs,
        due_date=earliest_due,
        payment_link=link,
    )

    if force_skip_reason:
        log = ReminderLog.objects.create(
            farmer=farmer,
            charge=charge,
            notice=None,
            outstanding_amount=q2(outstanding),
            language=language,
            template_ref=template_ref,
            body=body,
            reminder_type=reminder_type,
            source=source,
            policy_stage=policy_stage,
            initiating_user=actor,
            status="skipped",
            failure_reason=force_skip_reason[:255],
            idempotency_key=idempotency_key,
        )
        return log, True

    phone = normalize_contact(farmer.phone)
    notice_key = f"khata_reminder:{idempotency_key}"
    notice, _ = Notice.objects.get_or_create(
        key=notice_key,
        defaults={
            "request_id": invoices[0]["request_id"] if invoices and invoices[0]["request_id"] else None,
            "recipient": phone,
            "kind": "reminder",
            "body": body,
            "state": "pending",
        },
    )
    log = ReminderLog.objects.create(
        farmer=farmer,
        charge=charge,
        notice=notice,
        outstanding_amount=q2(outstanding),
        language=language,
        template_ref=template_ref,
        body=body,
        reminder_type=reminder_type,
        source=source,
        policy_stage=policy_stage,
        initiating_user=actor,
        status=NOTICE_TO_REMINDER_STATUS.get(notice.state, "pending"),
        sent_at=notice.sent,
        provider_ref=notice.sid,
        idempotency_key=idempotency_key,
    )
    return log, True


def sync_reminder_statuses():
    """Pull authoritative delivery state updates from desk.Notice (never guesses delivery)."""
    pending_logs = ReminderLog.objects.select_related("notice").filter(
        notice__isnull=False,
        status__in=("pending", "submitted", "sent"),
    )
    updated = 0
    for log in pending_logs:
        target_status = NOTICE_TO_REMINDER_STATUS.get(log.notice.state, log.status)
        if (
            target_status != log.status
            or log.provider_ref != log.notice.sid
            or log.sent_at != log.notice.sent
        ):
            log.status = target_status
            log.provider_ref = log.notice.sid
            log.sent_at = log.notice.sent
            if target_status == "failed" and not log.failure_reason:
                log.failure_reason = "Provider rejected or failed delivery."
            log.save(update_fields=["status", "provider_ref", "sent_at", "failure_reason"])
            updated += 1
    return updated


def send_invoice_reminder(*, actor_id, charge_id, token, language=None, base_url=""):
    def apply(actor, charge):
        policy = get_reminder_policy()
        invs = [i for i in get_invoices(today=timezone.localdate()) if i["id"] == charge.pk]
        if not invs:
            raise Problem(404, "not_found", "Invoice unavailable.")
        inv = invs[0]
        if inv["status"] in ("Paid", "Cancelled", "Written off") or inv["outstanding"] <= ZERO:
            raise Problem(409, "already_closed", "Cannot send reminder for a settled, cancelled or written-off invoice.")
        farmer = Farmer.objects.filter(pk=inv["farmer_id"]).first()
        if not farmer:
            raise Problem(422, "invalid_recipient", "Invoice has no valid farmer record.")
        lang = _resolve_language(farmer, override=language, policy=policy)
        phone = normalize_contact(farmer.phone)
        if not phone:
            raise Problem(422, "invalid_recipient", "Farmer has no valid WhatsApp phone number.")
        if is_opted_out(phone):
            log, _ = _enqueue_and_log(
                farmer=farmer, charge=charge, invoices=[inv], outstanding=inv["outstanding"],
                reminder_type="invoice", source="manual", actor=actor, language=lang,
                idempotency_key=f"inv:{charge.pk}:{token}", policy_stage="manual",
                base_url=base_url, force_skip_reason="Recipient opted out of WhatsApp messages.",
            )
            return log.pk, "skipped"
        if _check_recent_duplicate(farmer, charge.pk, policy):
            raise Problem(409, "duplicate_reminder", f"A reminder was already queued within the last {policy.min_interval_hours} hours.")
        if _attempt_count(farmer, charge.pk) >= policy.max_attempts_per_invoice:
            raise Problem(409, "max_attempts", "Maximum reminder attempts reached for this invoice.")

        log, created = _enqueue_and_log(
            farmer=farmer, charge=charge, invoices=[inv], outstanding=inv["outstanding"],
            reminder_type="invoice", source="manual", actor=actor, language=lang,
            idempotency_key=f"inv:{charge.pk}:{token}", policy_stage="manual",
            base_url=base_url,
        )
        return log.pk, "queued" if created else "already_queued"

    return execute(
        actor_id=actor_id,
        roles="DO",
        token=token,
        action="khata_remind_invoice",
        subject=f"charge:{charge_id}",
        payload={"language": language or ""},
        scope=lambda _: Charge.objects.filter(pk=charge_id).first(),
        apply=apply,
    )


def send_farmer_reminder(*, actor_id, farmer_id, token, language=None, base_url="", reminder_type="farmer"):
    def apply(actor, farmer):
        policy = get_reminder_policy()
        open_invs = [
            i for i in get_invoices(farmer=farmer, today=timezone.localdate())
            if i["outstanding"] > ZERO and i["status"] not in ("Paid", "Cancelled", "Written off")
        ]
        if not open_invs:
            raise Problem(409, "already_closed", "This farmer has no unpaid or partially paid invoices.")
        total_due = sum((i["outstanding"] for i in open_invs), ZERO)
        lang = _resolve_language(farmer, override=language, policy=policy)
        phone = normalize_contact(farmer.phone)
        if not phone:
            raise Problem(422, "invalid_recipient", "Farmer has no valid WhatsApp phone number.")
        if is_opted_out(phone):
            log, _ = _enqueue_and_log(
                farmer=farmer, charge=None, invoices=open_invs, outstanding=total_due,
                reminder_type=reminder_type, source="manual", actor=actor, language=lang,
                idempotency_key=f"farmer:{farmer.pk}:{token}", policy_stage="manual",
                base_url=base_url, force_skip_reason="Recipient opted out of WhatsApp messages.",
            )
            return log.pk, "skipped"
        if _check_recent_duplicate(farmer, None, policy):
            raise Problem(409, "duplicate_reminder", f"A consolidated reminder was already queued within the last {policy.min_interval_hours} hours.")

        log, created = _enqueue_and_log(
            farmer=farmer, charge=None, invoices=open_invs, outstanding=total_due,
            reminder_type=reminder_type, source="manual", actor=actor, language=lang,
            idempotency_key=f"farmer:{farmer.pk}:{token}", policy_stage="manual",
            base_url=base_url,
        )
        return log.pk, "queued" if created else "already_queued"

    return execute(
        actor_id=actor_id,
        roles="DO",
        token=token,
        action="khata_remind_farmer",
        subject=f"farmer:{farmer_id}",
        payload={"language": language or "", "type": reminder_type},
        scope=lambda _: Farmer.objects.filter(pk=farmer_id).first(),
        apply=apply,
    )


def send_bulk_reminders(*, actor_id, farmer_ids, token, language=None, base_url="", reminder_type="bulk"):
    """Queue consolidated reminders for multiple selected farmers or a village, skipping ineligible ones."""
    results = {"queued": 0, "skipped": 0, "errors": []}
    for fid in farmer_ids:
        try:
            ack = send_farmer_reminder(
                actor_id=actor_id,
                farmer_id=fid,
                token=uuid4(),
                language=language,
                base_url=base_url,
                reminder_type=reminder_type,
            )
            if ack["status"] in ("queued", "already_queued"):
                results["queued"] += 1
            else:
                results["skipped"] += 1
        except Problem as exc:
            results["skipped"] += 1
            results["errors"].append({"farmer_id": fid, "reason": exc.data["message"]})
    return results


def send_village_reminders(*, actor_id, village_id, token, language=None, base_url=""):
    village = Village.objects.filter(pk=village_id).first()
    if not village:
        raise Problem(404, "not_found", "Village unavailable.")
    farmer_ids = list(
        Farmer.objects.filter(village=village).order_by("pk").values_list("pk", flat=True)
    )
    return send_bulk_reminders(
        actor_id=actor_id,
        farmer_ids=farmer_ids,
        token=token,
        language=language,
        base_url=base_url,
        reminder_type="village",
    )


def update_reminder_policy(*, actor_id, token, payload):
    allowed = {
        "enabled", "default_payment_days", "days_before_due", "remind_on_due",
        "days_after_due", "overdue_interval_days", "min_interval_hours",
        "max_attempts_per_invoice", "eligible_statuses", "preferred_language",
    }
    if not isinstance(payload, dict) or payload.keys() - allowed:
        raise Problem(400, "malformed", "Check reminder policy fields.")

    def apply(actor, policy):
        if "enabled" in payload:
            policy.enabled = bool(payload["enabled"])
        if "default_payment_days" in payload:
            val = payload["default_payment_days"]
            if val is not None and (type(val) is not int or not 0 <= val <= 365):
                raise Problem(422, "invalid_days", "Default payment days must be 0–365 or blank.")
            policy.default_payment_days = val
        for field in ("days_before_due", "days_after_due", "min_interval_hours"):
            if field in payload:
                val = payload[field]
                if type(val) is not int or not 0 <= val <= 365:
                    raise Problem(422, "invalid_value", f"Invalid {field}.")
                setattr(policy, field, val)
        for field in ("overdue_interval_days", "max_attempts_per_invoice"):
            if field in payload:
                val = payload[field]
                if type(val) is not int or not 1 <= val <= 365:
                    raise Problem(422, "invalid_value", f"Invalid {field}.")
                setattr(policy, field, val)
        if "remind_on_due" in payload:
            policy.remind_on_due = bool(payload["remind_on_due"])
        if "eligible_statuses" in payload:
            statuses = payload["eligible_statuses"]
            if not isinstance(statuses, list) or not all(s in ("Unpaid", "Partially paid") for s in statuses):
                raise Problem(422, "invalid_statuses", "Eligible statuses must be Unpaid and/or Partially paid.")
            policy.eligible_statuses = statuses
        if "preferred_language" in payload:
            if payload["preferred_language"] not in ("auto", "en", "hi"):
                raise Problem(422, "invalid_language", "Choose auto, en or hi.")
            policy.preferred_language = payload["preferred_language"]
        policy.updated_by = actor
        policy.version += 1
        policy.save()
        return policy.pk, "updated"

    return execute(
        actor_id=actor_id,
        roles="O",
        token=token,
        action="reminder_policy_update",
        subject="reminder_policy:1",
        payload=payload,
        scope=lambda _: get_reminder_policy(),
        apply=apply,
    )


def serialize_policy(policy=None):
    p = policy or get_reminder_policy()
    return {
        "enabled": p.enabled,
        "default_payment_days": p.default_payment_days,
        "days_before_due": p.days_before_due,
        "remind_on_due": p.remind_on_due,
        "days_after_due": p.days_after_due,
        "overdue_interval_days": p.overdue_interval_days,
        "min_interval_hours": p.min_interval_hours,
        "max_attempts_per_invoice": p.max_attempts_per_invoice,
        "eligible_statuses": p.eligible_statuses or ["Unpaid", "Partially paid"],
        "preferred_language": p.preferred_language,
        "version": p.version,
    }


def reminder_history(params=None):
    params = params or {}
    sync_reminder_statuses()
    qs = ReminderLog.objects.select_related("farmer__village", "charge", "initiating_user", "notice").order_by(
        "-created_at", "-pk"
    )
    if params.get("farmer") and str(params["farmer"]).isdigit():
        qs = qs.filter(farmer_id=int(params["farmer"]))
    if params.get("charge") and str(params["charge"]).isdigit():
        qs = qs.filter(charge_id=int(params["charge"]))
    if params.get("status"):
        qs = qs.filter(status=params["status"])
    if params.get("source"):
        qs = qs.filter(source=params["source"])
    q = (params.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(farmer__name__icontains=q) | Q(body__icontains=q) | Q(provider_ref__icontains=q))
    items = [
        {
            "id": log.pk,
            "farmer_id": log.farmer_id,
            "farmer_name": log.farmer.name,
            "village_name": log.farmer.village.name,
            "charge_id": log.charge_id,
            "invoice_number": invoice_number(log.charge_id) if log.charge_id else "Consolidated",
            "outstanding_amount": fmt(log.outstanding_amount),
            "language": log.language,
            "template_ref": log.template_ref,
            "body": log.body,
            "reminder_type": log.reminder_type,
            "source": log.source,
            "policy_stage": log.policy_stage,
            "initiating_user": log.initiating_user.username if log.initiating_user else "Scheduler",
            "requested_at": log.created_at.isoformat(),
            "sent_at": log.sent_at.isoformat() if log.sent_at else None,
            "provider_ref": log.provider_ref,
            "status": log.status,
            "failure_reason": log.failure_reason,
            "retry_count": log.retry_count,
            "last_retry_at": log.last_retry_at.isoformat() if log.last_retry_at else None,
        }
        for log in qs[:200]
    ]
    return {"items": items, "policy": serialize_policy()}


def _policy_stage_for(inv, today, policy):
    if inv["due_date"] is None:
        return None
    delta = (today - inv["due_date"]).days
    if delta == -policy.days_before_due and policy.days_before_due > 0:
        return "before_due"
    if delta == 0 and policy.remind_on_due:
        return "on_due"
    if delta == policy.days_after_due and policy.days_after_due > 0:
        return "after_due"
    if delta > policy.days_after_due and (delta - policy.days_after_due) % policy.overdue_interval_days == 0:
        return "periodic_overdue"
    return None


def run_automated_reminders(*, now=None, dry_run=False, force_enabled=False):
    """Idempotent automated reminder sweep suitable for cron / systemd timer / Task Scheduler."""
    now = now or timezone.now()
    today = timezone.localdate(now)
    policy = get_reminder_policy()
    if not policy.enabled and not force_enabled:
        return {"enabled": False, "queued": 0, "skipped": 0, "evaluated": 0, "dry_run": dry_run}

    eligible_statuses = set(policy.eligible_statuses or ["Unpaid", "Partially paid"])
    invoices = get_invoices(today=today)
    evaluated = queued = skipped = 0
    details = []

    for inv in invoices:
        if inv["outstanding"] <= ZERO or inv["status"] not in eligible_statuses:
            continue
        stage = _policy_stage_for(inv, today, policy)
        if not stage:
            continue
        evaluated += 1
        key = f"auto:{inv['id']}:{today.isoformat()}:{stage}"
        if ReminderLog.objects.filter(idempotency_key=key).exists():
            skipped += 1
            continue
        farmer = Farmer.objects.filter(pk=inv["farmer_id"]).first()
        if not farmer:
            skipped += 1
            continue
        if _attempt_count(farmer, inv["id"]) >= policy.max_attempts_per_invoice:
            skipped += 1
            continue
        if _check_recent_duplicate(farmer, inv["id"], policy):
            skipped += 1
            continue
        phone = normalize_contact(farmer.phone)
        skip_reason = ""
        if not phone:
            skip_reason = "No valid phone number."
        elif is_opted_out(phone):
            skip_reason = "Recipient opted out."
        lang = _resolve_language(farmer, policy=policy)
        if dry_run:
            details.append({
                "invoice": inv["invoice_number"],
                "farmer": farmer.name,
                "stage": stage,
                "amount": fmt(inv["outstanding"]),
                "language": lang,
                "action": "skip" if skip_reason else "queue",
                "reason": skip_reason,
            })
            if skip_reason:
                skipped += 1
            else:
                queued += 1
            continue
        log, created = _enqueue_and_log(
            farmer=farmer,
            charge=inv["charge"],
            invoices=[inv],
            outstanding=inv["outstanding"],
            reminder_type="invoice",
            source="automated",
            actor=None,
            language=lang,
            idempotency_key=key,
            policy_stage=stage,
            force_skip_reason=skip_reason,
        )
        if created and log.status != "skipped":
            queued += 1
        else:
            skipped += 1
    return {
        "enabled": policy.enabled,
        "date": today.isoformat(),
        "evaluated": evaluated,
        "queued": queued,
        "skipped": skipped,
        "dry_run": dry_run,
        "details": details,
    }
