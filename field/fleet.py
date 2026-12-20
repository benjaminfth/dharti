from django import forms
from django.db.models import Exists, OuterRef, Q, Sum
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from desk.booking import disrupt
from desk.bundles import unavailable
from desk.models import Event
from desk.views import filters, frontend_assets, invalid
from shared.commands import execute
from shared.errors import Problem
from shared.permissions import require_role

from .forms import FieldForm, reading as meter_field
from .models import Fault, Job, Machine, Movement, Part, Service
from .views import json_body


class FaultForm(FieldForm):
    error_message = "Check the fault details."
    detail = forms.CharField(max_length=255)
    reading = meter_field()
    idle = meter_field()
    reading.required = idle.required = False


def active_jobs(machine):
    return Job.objects.filter(state="running").filter(
        Q(machine=machine) | Q(attachment_id=machine.resource_id)
    )


def report(*, actor_id, machine_id, token, payload):
    if (not isinstance(payload, dict) or "detail" not in payload
            or any(not isinstance(v, str) or "\x00" in v for v in payload.values())):
        invalid()
    try:
        payload["detail"].encode()
    except UnicodeError:
        invalid()
    values = FaultForm(payload).validated()

    subject = f"machine:{machine_id}"

    def scope(actor):
        machines = Machine.objects.filter(pk=machine_id)
        if require_role(actor, "FMDO") == "F":
            jobs = Job.objects.filter(operator=actor).filter(
                Q(machine_id=OuterRef("pk")) | Q(attachment_id=OuterRef("resource_id"))
            )
            # Keep the original fault reporter in scope for exact replay.
            replay = Event.objects.filter(actor=actor, token=token, action="fault", subject=subject)
            machines = machines.filter(Exists(jobs.filter(state="running")) | Exists(replay))
        return machines.first()

    def apply(actor, machine):
        if machine.down or Fault.objects.filter(machine=machine, fixed=None).exists():
            raise Problem(409, "already_closed", "A fault is already open.")
        job = active_jobs(machine).defer("photo").select_related("machine").first()
        final, idle = values["reading"], values["idle"]
        if require_role(actor, "FMDO") == "F" and (not job or job.operator_id != actor.pk):
            raise Problem(404, "not_found", "Machine unavailable.")
        if job:
            if final is None or idle is None or final < job.machine.meter or final - job.initial < idle:
                raise Problem(422, "invalid_measurement", "Check the final and idle readings.")
            job.end = timezone.now()
            job.final, job.idle, job.state = final, idle, "interrupted"
            job.save(update_fields=["end", "final", "idle", "state"])
            prev_meter = job.machine.meter
            job.machine.meter = final
            job.machine.save(update_fields=["meter"])
            from .fleet_services import record_meter_log
            record_meter_log(
                machine=job.machine, previous=prev_meter, new=final,
                source="fault", actor=actor, job=job, reason=f"Interrupted by fault: {values['detail'][:120]}",
            )
            from ledger.posting import accrue_wage
            accrue_wage(job)
        elif final is not None or idle is not None:
            raise Problem(422, "invalid_measurement", "Readings require active work.")
        machine.down = True
        machine.save(update_fields=["down"])
        fault = Fault.objects.create(machine=machine, job=job, detail=values["detail"])
        from .fleet_services import sync_alerts
        sync_alerts(machine)
        disrupt(machine.resource)
        return fault.pk, "open"

    return execute(actor_id=actor_id, roles="FMDO", token=token, action="fault",
                   subject=subject, payload=payload, scope=scope, apply=apply)


def repair(*, actor_id, fault_id, token):
    def apply(actor, fault):
        if fault.fixed:
            raise Problem(409, "already_closed", "This fault is already repaired.")
        machine = fault.machine
        fault.fixed, fault.mechanic = timezone.now(), actor
        fault.save(update_fields=["fixed", "mechanic"])
        machine.down = False
        machine.save(update_fields=["down"])
        from .fleet_services import sync_alerts
        sync_alerts(machine)
        return fault.pk, "fixed"

    return execute(actor_id=actor_id, roles="MO", token=token, action="repair",
                   subject=f"fault:{fault_id}", payload={},
                   scope=lambda _: Fault.objects.filter(pk=fault_id).first(), apply=apply)


@require_POST
@csrf_protect
def fault_view(request, id):
    require_role(request.user, "FMDO")
    return JsonResponse(report(actor_id=request.user.pk, machine_id=id,
                               token=request.headers.get("Idempotency-Key"),
                               payload=json_body(request)))


@require_POST
@csrf_protect
def repair_view(request, id):
    require_role(request.user, "MO")
    if request.META.get("CONTENT_LENGTH", "0") not in ("", "0"):
        invalid()
    return JsonResponse(repair(actor_id=request.user.pk, fault_id=id,
                               token=request.headers.get("Idempotency-Key")))


@require_GET
def fleet_view(request, *, api=False):
    role = require_role(request.user, "MDO")
    params = filters(request, {"q", "page", "sort"} if api else {"q", "page", "sort", "type"})
    page, sort = params.get("page", "1"), params.get("sort", "id")
    if (not page.isascii() or not page.isdigit() or not 1 <= int(page) <= 2147483647
            or sort not in ("id", "-id")):
        invalid()
    page = int(page)
    machines = Machine.objects.select_related("resource", "resource__equipment_type").order_by(sort)
    if params.get("q"):
        machines = machines.filter(resource__code__icontains=params["q"])
    if code := params.get("type"):
        machines = machines.filter(Q(resource__equipment_type_id=code)
                                   | Q(resource__equipment_type=None, resource__kind=code))
    offset = (page - 1) * 25
    rows = list(machines[offset:offset + 26])
    busy = unavailable([m.resource_id for m in rows[:25]])
    items = [{"machine": m.pk, "code": m.resource.code, "meter": str(m.meter),
              "status": "down" if m.down else "busy" if m.resource_id in busy else "available"}
             for m in rows[:25]]
    context = {"items": items, "page": page, "has_more": len(rows) > 25}
    if api:
        return JsonResponse(context)
    page_rows = rows[:25]
    running = list(Job.objects.filter(state="running").filter(
        Q(machine__in=page_rows) | Q(attachment_id__in=[m.resource_id for m in page_rows])
    ).values("pk", "machine_id", "attachment_id", "machine__meter"))
    faults = Fault.objects.filter(fixed=None).order_by("-pk").values(
        "id", "machine__resource__code", "detail", "job_id", "created_at")
    types = {unit.resource.type_code: unit.resource.equipment_type.name
             if unit.resource.equipment_type else unit.resource.kind.title()
             for unit in Machine.objects.select_related("resource__equipment_type")}
    for item, machine in zip(items, page_rows):
        item["type_name"] = types.get(machine.resource.type_code)
        item["due"] = machine.due
        item["interval"] = machine.interval
        item["running"] = next(({"id": job["pk"], "meter": job["machine__meter"]} for job in running
                                if machine.pk == job["machine_id"]
                                or machine.resource_id == job["attachment_id"]), None)
        if machine.due is not None:
            remaining = machine.due - machine.meter
            if remaining <= 0:
                item["overdue"] = format(-remaining.normalize(), "f")
            elif remaining <= 10:
                item["approaching"] = format(remaining.normalize(), "f")
        item["serviceable"] = item["status"] == "available" and machine.interval is not None
    parts = Part.objects.annotate(balance=Sum("movement__delta", default=0)).order_by("sku")
    fleet = {**context, "faults": list(faults), "types": types,
             "parts": list(parts.values("id", "sku", "label", "minimum", "balance")),
             "services": list(Service.objects.order_by("-pk").values(
                 "id", "machine__resource__code", "reading", "cost", "created_at")[:25]),
             "movements": list(Movement.objects.order_by("-pk").values(
                 "id", "part__sku", "delta", "reason", "service_id", "created_at")[:25])}
    return render(request, "dashboard.html", {
        "title": "Fleet", "assets": frontend_assets(),
        "dashboard": {"fleet": fleet, "role": role, "username": request.user.username,
                      "expires": request.session.get_expiry_date()},
    })
