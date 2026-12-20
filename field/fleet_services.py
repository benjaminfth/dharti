"""Centralized Fleet Management services (engine hours, fuel, maintenance, alerts, parts, expenses, finance)."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from desk.bundles import unavailable
from desk.models import Request, Resource, Slot
from shared.commands import check_version, execute
from shared.errors import Problem
from .models import (
    Fault,
    Fill,
    Job,
    Machine,
    MaintenanceAlert,
    MaintenanceOrder,
    MeterLog,
    Movement,
    Part,
    RepairExpense,
    Service,
)

ZERO = Decimal("0.00")
PAISE = Decimal("0.01")
IST = timezone.get_default_timezone()


def _money(val):
    if val is None:
        return ZERO
    return Decimal(str(val)).quantize(PAISE, rounding=ROUND_HALF_UP)


def _parse_dec(raw, field_name, *, min_value=Decimal("0"), allow_zero=True, places=6):
    if raw is None or raw == "":
        raise Problem(422, "invalid_measurement", f"Enter a valid {field_name}.", {field_name: "Required."})
    try:
        val = Decimal(str(raw).strip())
    except (InvalidOperation, ValueError):
        raise Problem(422, "invalid_measurement", f"Enter a valid number for {field_name}.", {field_name: "Invalid number."})
    if not val.is_finite():
        raise Problem(422, "invalid_measurement", f"Invalid {field_name}.", {field_name: "Invalid number."})
    if val < min_value or (not allow_zero and val == 0):
        raise Problem(422, "invalid_measurement", f"Check {field_name}.", {field_name: "Value out of range."})
    return val


def _parse_dt(raw, field_name):
    if not isinstance(raw, str) or not raw.strip():
        raise Problem(422, "invalid_measurement", f"Choose a valid {field_name}.", {field_name: "Required."})
    dt = parse_datetime(raw.strip())
    if dt is None:
        raise Problem(422, "invalid_measurement", f"Choose a valid {field_name}.", {field_name: "Invalid date/time."})
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, IST)
    return dt


def record_meter_log(*, machine, previous, new, source, actor=None, job=None, service=None, reason=""):
    """Call inside the caller's Gate(pk=1) transaction when a machine meter changes."""
    now = timezone.now()
    machine.last_meter_at = now
    machine.save(update_fields=["last_meter_at"])
    log = MeterLog.objects.create(
        machine=machine,
        job=job,
        service=service,
        actor=actor,
        source=source,
        previous_reading=previous,
        new_reading=new,
        delta=new - previous,
        reason=(reason or "")[:255],
    )
    sync_alerts(machine)
    return log


def stock_status(balance, minimum):
    if balance <= 0:
        return "out_of_stock"
    if balance <= minimum:
        return "low_stock"
    return "in_stock"


def sync_alerts(machine):
    """Recalculate deduplicated active MaintenanceAlert records for a machine."""
    now = timezone.now()
    desired = {}

    if machine.down or Fault.objects.filter(machine=machine, fixed=None).exists():
        key = f"machine:{machine.pk}:breakdown"
        desired[key] = {
            "kind": "breakdown",
            "severity": "critical",
            "title": f"{machine.resource.code} breakdown reported",
            "detail": "Machine is currently down and unavailable for assignments.",
            "current_meter": machine.meter,
            "threshold_meter": machine.due,
        }

    if machine.due is not None and machine.is_powered:
        remaining = machine.due - machine.meter
        threshold = machine.approaching_threshold or Decimal("10")
        if remaining < 0:
            key = f"machine:{machine.pk}:service:{machine.due}"
            desired[key] = {
                "kind": "overdue",
                "severity": "critical",
                "title": f"{machine.resource.code} service overdue",
                "detail": f"Overdue by {(-remaining).normalize():f} h (due at {machine.due.normalize():f} h).",
                "current_meter": machine.meter,
                "threshold_meter": machine.due,
            }
        elif remaining == 0:
            key = f"machine:{machine.pk}:service:{machine.due}"
            desired[key] = {
                "kind": "due",
                "severity": "warning",
                "title": f"{machine.resource.code} service due now",
                "detail": f"Current meter reached service threshold ({machine.due.normalize():f} h).",
                "current_meter": machine.meter,
                "threshold_meter": machine.due,
            }
        elif remaining <= threshold:
            key = f"machine:{machine.pk}:service:{machine.due}"
            desired[key] = {
                "kind": "approaching",
                "severity": "info",
                "title": f"{machine.resource.code} service approaching",
                "detail": f"Due in {remaining.normalize():f} h (at {machine.due.normalize():f} h).",
                "current_meter": machine.meter,
                "threshold_meter": machine.due,
            }

    for order in MaintenanceOrder.objects.filter(machine=machine, status__in=("scheduled", "in_progress")):
        key = f"order:{order.pk}:scheduled"
        desired[key] = {
            "kind": "scheduled",
            "severity": "info" if order.status == "scheduled" else "warning",
            "title": f"{machine.resource.code} maintenance: {order.title}",
            "detail": f"{order.status.replace('_', ' ').title()} ({timezone.localtime(order.scheduled_start):%d %b %Y, %I:%M %p}).",
            "current_meter": machine.meter,
            "threshold_meter": machine.due,
        }

    existing_active = {
        a.unique_key: a
        for a in MaintenanceAlert.objects.filter(machine=machine, active=True)
    }
    for key, data in desired.items():
        obj = existing_active.pop(key, None)
        if obj:
            changed = False
            for f, v in data.items():
                if getattr(obj, f) != v:
                    setattr(obj, f, v)
                    changed = True
            if changed:
                obj.save(update_fields=[*data.keys()])
        else:
            MaintenanceAlert.objects.update_or_create(
                unique_key=key,
                defaults={"machine": machine, "active": True, "resolved_at": None, **data},
            )
    for stale in existing_active.values():
        stale.active = False
        stale.resolved_at = now
        stale.save(update_fields=["active", "resolved_at"])


def adjust_meter(*, actor_id, machine_id, token, payload):
    """Authorized manual engine-hour meter correction with mandatory reason."""
    if not isinstance(payload, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    new_reading = _parse_dec(payload.get("reading"), "reading", min_value=Decimal("0"))
    reason = str(payload.get("reason", "")).strip()
    if not reason or len(reason) > 255:
        raise Problem(422, "invalid_measurement", "Provide a correction reason (max 255 characters).", {"reason": "Required."})

    def apply(actor, machine):
        if not machine.is_powered:
            raise Problem(422, "invalid_measurement", "Attachments do not have independent engine-hour meters.")
        previous = machine.meter
        machine.meter = new_reading
        machine.last_meter_at = timezone.now()
        machine.save(update_fields=["meter", "last_meter_at"])
        log = MeterLog.objects.create(
            machine=machine, actor=actor, source="manual",
            previous_reading=previous, new_reading=new_reading,
            delta=new_reading - previous, reason=reason,
        )
        sync_alerts(machine)
        return log.pk, "adjusted"

    return execute(
        actor_id=actor_id, roles="OM", token=token, action="adjust_meter",
        subject=f"machine:{machine_id}", payload={"reading": str(new_reading), "reason": reason},
        scope=lambda _: Machine.objects.select_related("resource").filter(pk=machine_id).first(),
        apply=apply,
    )


def update_service_config(*, actor_id, machine_id, token, payload):
    if not isinstance(payload, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    interval = _parse_dec(payload.get("interval"), "interval", min_value=Decimal("0.000001"), allow_zero=False)
    threshold = _parse_dec(payload.get("approaching_threshold", "10"), "approaching_threshold", min_value=Decimal("0"))
    last_service_raw = payload.get("last_service_meter")

    def apply(actor, machine):
        if not machine.is_powered:
            raise Problem(422, "invalid_measurement", "Service intervals apply to powered machines.")
        machine.interval = interval
        machine.approaching_threshold = threshold
        if last_service_raw not in (None, ""):
            lsm = _parse_dec(last_service_raw, "last_service_meter", min_value=Decimal("0"))
            machine.last_service_meter = lsm
            machine.due = lsm + interval
        elif machine.last_service_meter is not None:
            machine.due = machine.last_service_meter + interval
        else:
            machine.due = machine.meter + interval
        machine.save(update_fields=["interval", "approaching_threshold", "last_service_meter", "due"])
        sync_alerts(machine)
        return machine.pk, "configured"

    return execute(
        actor_id=actor_id, roles="OMD", token=token, action="service_config",
        subject=f"machine:{machine_id}", payload={k: str(v) for k, v in payload.items()},
        scope=lambda _: Machine.objects.select_related("resource").filter(pk=machine_id).first(),
        apply=apply,
    )


def record_staff_fuel(*, actor_id, machine_id, token, payload):
    if not isinstance(payload, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    litres = _parse_dec(payload.get("litres"), "litres", min_value=Decimal("0.000001"), allow_zero=False)
    cost = _money(_parse_dec(payload.get("cost"), "cost", min_value=Decimal("0")))
    note = str(payload.get("note", "")).strip()[:255]
    job_id = payload.get("job_id")
    if job_id in ("", None):
        job_id = None
    else:
        try:
            job_id = int(job_id)
        except (TypeError, ValueError):
            raise Problem(400, "malformed", "Invalid job reference.")
    meter_raw = payload.get("meter_reading")
    meter_reading = _parse_dec(meter_raw, "meter_reading", min_value=Decimal("0")) if meter_raw not in (None, "") else None
    fueled_raw = payload.get("fueled_at")
    fueled_at = _parse_dt(fueled_raw, "fueled_at") if fueled_raw not in (None, "") else None
    unit_price = (cost / litres).quantize(PAISE, rounding=ROUND_HALF_UP)

    def apply(actor, machine):
        job = None
        if job_id is not None:
            job = Job.objects.filter(pk=job_id).filter(
                Q(machine=machine) | Q(attachment_id=machine.resource_id)
            ).first()
            if not job:
                raise Problem(422, "invalid_measurement", "That job is not associated with this machine.")
        fill = Fill.objects.create(
            machine=machine,
            job=job,
            recorded_by=actor,
            litres=litres,
            cost=cost,
            unit_price=unit_price,
            fueled_at=fueled_at or timezone.now(),
            meter_reading=meter_reading,
            note=note,
        )
        return fill.pk, "recorded"

    return execute(
        actor_id=actor_id, roles="OMD", token=token, action="staff_fuel",
        subject=f"machine:{machine_id}",
        payload={"litres": str(litres), "cost": str(cost), "job_id": job_id, "note": note, "fueled_at": fueled_raw or ""},
        scope=lambda _: Machine.objects.filter(pk=machine_id).first(),
        apply=apply,
    )


def schedule_maintenance(*, actor_id, machine_id, token, payload):
    if not isinstance(payload, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    title = str(payload.get("title", "")).strip()[:150]
    description = str(payload.get("description", "")).strip()[:255]
    if not title:
        raise Problem(422, "invalid_measurement", "Enter a maintenance title.", {"title": "Required."})
    start = _parse_dt(payload.get("scheduled_start"), "scheduled_start")
    end = _parse_dt(payload.get("scheduled_end"), "scheduled_end")
    if end <= start:
        raise Problem(422, "invalid_measurement", "End time must be after start time.")

    def apply(actor, machine):
        if Slot.objects.filter(resource_id=machine.resource_id, released=None, start__lt=end, end__gt=start).exists():
            raise Problem(409, "slot_taken", "This machine has a conflicting reservation during that maintenance window.")
        order = MaintenanceOrder.objects.create(
            machine=machine,
            created_by=actor,
            assigned_to=actor if actor.groups.filter(name="M").exists() else None,
            title=title,
            description=description,
            scheduled_start=start,
            scheduled_end=end,
            status="scheduled",
        )
        Slot.objects.create(
            resource_id=machine.resource_id,
            request=None,
            start=start,
            end=end,
            reason="leave",
        )
        sync_alerts(machine)
        return order.pk, "scheduled"

    return execute(
        actor_id=actor_id, roles="OMD", token=token, action="schedule_maintenance",
        subject=f"machine:{machine_id}",
        payload={"title": title, "scheduled_start": start.isoformat(), "scheduled_end": end.isoformat(), "description": description},
        scope=lambda _: Machine.objects.select_related("resource").filter(pk=machine_id).first(),
        apply=apply,
    )


def update_maintenance_order(*, actor_id, order_id, token, payload):
    if not isinstance(payload, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    action_name = payload.get("action")
    version = payload.get("version")
    if action_name not in ("start", "complete", "cancel") or type(version) is not int or version < 1:
        raise Problem(400, "malformed", "Provide a valid action and version.")

    def scope(actor):
        return MaintenanceOrder.objects.select_related("machine__resource").filter(pk=order_id).first()

    def apply(actor, order):
        check_version(order, version)
        machine = order.machine
        now = timezone.now()
        if action_name == "start":
            if order.status != "scheduled":
                raise Problem(409, "already_closed", "Only scheduled maintenance can be started.")
            if Job.objects.filter(Q(machine=machine) | Q(attachment_id=machine.resource_id), state="running").exists():
                raise Problem(409, "slot_taken", "Finish or interrupt the active field job before starting maintenance.")
            order.status = "in_progress"
            order.version += 1
            order.save(update_fields=["status", "version"])
            machine.down = True
            machine.save(update_fields=["down"])
            sync_alerts(machine)
            return order.pk, "in_progress"

        if action_name == "cancel":
            if order.status not in ("scheduled", "in_progress"):
                raise Problem(409, "already_closed", "This maintenance order is already closed.")
            was_in_progress = order.status == "in_progress"
            order.status = "cancelled"
            order.version += 1
            order.save(update_fields=["status", "version"])
            Slot.objects.filter(
                resource_id=machine.resource_id, request=None, reason="leave",
                start=order.scheduled_start, end=order.scheduled_end, released=None,
            ).update(released=now)
            if was_in_progress and not Fault.objects.filter(machine=machine, fixed=None).exists():
                machine.down = False
                machine.save(update_fields=["down"])
            sync_alerts(machine)
            return order.pk, "cancelled"

        # complete
        if order.status not in ("scheduled", "in_progress"):
            raise Problem(409, "already_closed", "This maintenance order is already closed.")
        cost = _money(_parse_dec(payload.get("cost", "0.00"), "cost", min_value=Decimal("0")))
        completion_meter = _parse_dec(
            payload.get("completion_meter", str(machine.meter)),
            "completion_meter",
            min_value=machine.meter,
        )
        previous_meter = machine.meter
        svc = Service.objects.create(machine=machine, reading=completion_meter, cost=cost, mechanic=actor)
        machine.meter = completion_meter
        machine.last_service_meter = completion_meter
        machine.last_service_at = now
        if machine.interval:
            machine.due = completion_meter + machine.interval
        if not Fault.objects.filter(machine=machine, fixed=None).exists():
            machine.down = False
        machine.last_meter_at = now
        machine.save(update_fields=["meter", "last_service_meter", "last_service_at", "due", "down", "last_meter_at"])
        if completion_meter != previous_meter:
            MeterLog.objects.create(
                machine=machine, service=svc, actor=actor, source="service",
                previous_reading=previous_meter, new_reading=completion_meter,
                delta=completion_meter - previous_meter, reason=f"Maintenance #{order.pk}: {order.title}",
            )
        Slot.objects.filter(
            resource_id=machine.resource_id, request=None, reason="leave",
            start=order.scheduled_start, end=order.scheduled_end, released=None,
        ).update(released=now)
        order.status = "completed"
        order.completion_meter = completion_meter
        order.completed_at = now
        order.service = svc
        order.version += 1
        order.save(update_fields=["status", "completion_meter", "completed_at", "service", "version"])
        sync_alerts(machine)
        return order.pk, "completed"

    return execute(
        actor_id=actor_id, roles="OMD", token=token, action="maintenance_order",
        subject=f"order:{order_id}", payload={"action": action_name, "version": version},
        scope=scope, apply=apply,
    )


def create_part(*, actor_id, token, payload):
    if not isinstance(payload, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    sku = str(payload.get("sku", "")).strip().upper()[:64]
    label = str(payload.get("label", "")).strip()[:150]
    description = str(payload.get("description", "")).strip()[:255]
    category = str(payload.get("category", "")).strip()[:64]
    compatible_types = str(payload.get("compatible_types", "")).strip()[:255]
    unit = str(payload.get("unit", "unit")).strip()[:24] or "unit"
    unit_cost = _money(_parse_dec(payload.get("unit_cost", "0.00"), "unit_cost", min_value=Decimal("0")))
    try:
        minimum = int(payload.get("minimum", 0))
        opening = int(payload.get("opening_stock", 0))
    except (TypeError, ValueError):
        raise Problem(422, "invalid_measurement", "Minimum and opening stock must be whole numbers.")
    if not sku or not label or minimum < 0 or opening < 0:
        raise Problem(422, "invalid_measurement", "Provide SKU, name, and non-negative quantities.")

    def apply(actor, _):
        if Part.objects.filter(sku=sku).exists():
            raise Problem(409, "duplicate_reference", "A part with that SKU already exists.")
        part = Part.objects.create(
            sku=sku, label=label, description=description, category=category,
            compatible_types=compatible_types, unit=unit, unit_cost=unit_cost, minimum=minimum,
        )
        if opening > 0:
            Movement.objects.create(
                part=part, delta=opening, kind="receipt", unit_cost=unit_cost,
                reason="Opening stock", recorded_by=actor,
            )
        return part.pk, "created"

    return execute(
        actor_id=actor_id, roles="OM", token=token, action="create_part",
        subject=f"part:{sku}", payload={"sku": sku, "label": label, "minimum": minimum, "opening": opening},
        scope=lambda _: True, apply=apply,
    )


def record_repair_expense(*, actor_id, machine_id, token, payload):
    if not isinstance(payload, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    description = str(payload.get("description", "")).strip()[:255]
    if not description:
        raise Problem(422, "invalid_measurement", "Enter a repair description.", {"description": "Required."})
    parts_cost = _money(_parse_dec(payload.get("parts_cost", "0.00"), "parts_cost"))
    labour_cost = _money(_parse_dec(payload.get("labour_cost", "0.00"), "labour_cost"))
    external_cost = _money(_parse_dec(payload.get("external_cost", "0.00"), "external_cost"))
    other_cost = _money(_parse_dec(payload.get("other_cost", "0.00"), "other_cost"))
    total_cost = parts_cost + labour_cost + external_cost + other_cost
    receipt_ref = str(payload.get("receipt_ref", "")).strip()[:128]
    note = str(payload.get("note", "")).strip()[:255]
    date_raw = payload.get("expense_date")
    exp_date = parse_date(date_raw) if isinstance(date_raw, str) and date_raw else timezone.localdate()
    if exp_date is None:
        raise Problem(422, "invalid_measurement", "Choose a valid expense date.")
    fault_id = payload.get("fault_id")
    if fault_id in ("", None):
        fault_id = None
    else:
        fault_id = int(fault_id)
    service_id = payload.get("service_id")
    if service_id in ("", None):
        service_id = None
    else:
        service_id = int(service_id)

    def apply(actor, machine):
        if fault_id is not None and not Fault.objects.filter(pk=fault_id, machine=machine).exists():
            raise Problem(404, "not_found", "Fault not found for this machine.")
        if service_id is not None:
            if not Service.objects.filter(pk=service_id, machine=machine).exists():
                raise Problem(404, "not_found", "Service not found for this machine.")
            if RepairExpense.objects.filter(service_id=service_id).exists():
                raise Problem(409, "already_closed", "A repair expense is already linked to that service.")
        exp = RepairExpense.objects.create(
            machine=machine,
            service_id=service_id,
            fault_id=fault_id,
            description=description,
            parts_cost=parts_cost,
            labour_cost=labour_cost,
            external_cost=external_cost,
            other_cost=other_cost,
            total_cost=total_cost,
            expense_date=exp_date,
            recorded_by=actor,
            receipt_ref=receipt_ref,
            note=note,
        )
        return exp.pk, "recorded"

    return execute(
        actor_id=actor_id, roles="OM", token=token, action="repair_expense",
        subject=f"machine:{machine_id}",
        payload={"description": description, "total": str(total_cost), "date": exp_date.isoformat(), "service_id": service_id, "fault_id": fault_id},
        scope=lambda _: Machine.objects.filter(pk=machine_id).first(),
        apply=apply,
    )


def affected_bookings_for_machine(machine):
    """List bookings impacted by breakdown/maintenance with compatible alternative machines."""
    from desk.models import Notice
    now = timezone.now()
    down_ids = set(Machine.objects.filter(down=True).values_list("resource_id", flat=True))
    busy = unavailable(list(Resource.objects.filter(kind=machine.resource.kind).values_list("pk", flat=True)))
    alternatives = list(
        Resource.objects.filter(kind=machine.resource.kind, active=True)
        .exclude(pk=machine.resource_id)
        .exclude(pk__in=down_ids)
        .exclude(pk__in=busy)
        .order_by("code")
        .values("id", "code")
    )
    released_ids = set(
        Slot.objects.filter(resource_id=machine.resource_id, reason="booking", released__isnull=False)
        .values_list("request_id", flat=True)
    )
    change_req_ids = set(
        Notice.objects.filter(kind="change", request_id__in=released_ids, request__state="queued")
        .values_list("request_id", flat=True)
    )
    affected = []
    for req in (
        Request.objects.filter(pk__in=change_req_ids, state="queued")
        .select_related("farmer", "plot__village")
        .order_by("created_at", "pk")
    ):
        affected.append({
            "request_id": req.pk,
            "farmer": req.farmer.name if req.farmer_id else f"#{req.pk}",
            "village": (req.plot or req.farmer).village.name if (req.plot_id or req.farmer_id) else "—",
            "service": req.service,
            "desired": req.desired,
            "day": timezone.localdate(req.desired).isoformat() if req.desired else "",
            "created_at": req.created_at,
            "alternatives": alternatives,
            "reason": "Machine breakdown / maintenance recovery",
        })
    return affected


def _date_window(from_str, to_str):
    today = timezone.localdate()
    start_day = parse_date(from_str) if from_str else today.replace(day=1)
    end_day = parse_date(to_str) if to_str else today
    if not start_day:
        start_day = today.replace(day=1)
    if not end_day:
        end_day = today
    if end_day < start_day:
        start_day, end_day = end_day, start_day
    start = timezone.make_aware(datetime.combine(start_day, time.min), IST)
    end = timezone.make_aware(datetime.combine(end_day + timedelta(days=1), time.min), IST)
    return start_day, end_day, start, end


def machine_detail_context(machine_id, *, from_str="", to_str="", job_status="", job_q=""):
    from ledger.models import Charge, Receipt, Wage

    machine = (
        Machine.objects.select_related("resource", "resource__equipment_type")
        .filter(pk=machine_id)
        .first()
    )
    if not machine:
        return None
    sync_alerts(machine)
    start_day, end_day, start_dt, end_dt = _date_window(from_str, to_str)

    # Engine-hour stats
    jobs_all = list(
        Job.objects.filter(Q(machine=machine) | Q(attachment_id=machine.resource_id))
        .select_related("request__farmer", "request__plot__village", "operator", "charge")
        .defer("photo")
        .order_by("-start", "-pk")
    )
    total_engine = sum(((j.final - j.initial) for j in jobs_all if j.final is not None), Decimal("0"))
    total_downtime = sum((j.idle for j in jobs_all if j.final is not None), Decimal("0"))
    total_productive = max(Decimal("0"), total_engine - total_downtime)
    total_acres = sum((j.acres for j in jobs_all if j.acres is not None), Decimal("0"))

    meter_logs = list(
        MeterLog.objects.filter(machine=machine)
        .select_related("actor", "job", "service")
        .order_by("-created_at", "-pk")[:50]
    )

    # Job history filtering
    job_rows = []
    for j in jobs_all:
        if job_status and j.state != job_status:
            continue
        if job_q:
            hay = " ".join([
                f"#{j.pk}", f"#{j.request_id}",
                j.request.farmer.name if j.request.farmer_id else "",
                j.operator.username,
                j.request.service or "",
            ]).lower()
            if job_q.lower() not in hay:
                continue
        eng_h = (j.final - j.initial) if j.final is not None else None
        prod_h = max(Decimal("0"), eng_h - j.idle) if eng_h is not None else None
        is_primary = j.machine_id == machine.pk
        charge = getattr(j, "charge", None) if is_primary else None
        job_rows.append({
            "job": j,
            "engine_hours": eng_h,
            "productive_hours": prod_h,
            "is_primary": is_primary,
            "charge": charge,
        })

    # Upcoming reserved assignments
    upcoming_slots = list(
        Slot.objects.filter(
            resource_id=machine.resource_id, released=None, reason="booking",
            request__state="reserved",
        )
        .select_related("request__farmer", "request__plot__village")
        .order_by("start")
    )

    # Fuel history (date-filtered)
    fills = list(
        Fill.objects.filter(machine=machine, created_at__gte=start_dt, created_at__lt=end_dt)
        .select_related("job", "recorded_by")
        .order_by("-created_at", "-pk")
    )
    total_litres = sum((f.litres for f in fills), Decimal("0"))
    fuel_cost = sum((f.cost for f in fills), ZERO)
    avg_price = (fuel_cost / total_litres).quantize(PAISE, rounding=ROUND_HALF_UP) if total_litres > 0 else ZERO

    # Maintenance & alerts
    orders = list(
        MaintenanceOrder.objects.filter(machine=machine)
        .select_related("assigned_to", "service")
        .order_by("-scheduled_start", "-pk")
    )
    services = list(
        Service.objects.filter(machine=machine)
        .select_related("mechanic")
        .order_by("-created_at", "-pk")
    )
    alerts = list(MaintenanceAlert.objects.filter(machine=machine, active=True).order_by("-severity", "-created_at"))
    faults = list(Fault.objects.filter(machine=machine).select_related("mechanic", "job").order_by("-created_at", "-pk"))
    affected = affected_bookings_for_machine(machine)

    # Repair expenses (avoid double counting Service.cost if RepairExpense is linked to that Service)
    expenses = list(
        RepairExpense.objects.filter(machine=machine, expense_date__gte=start_day, expense_date__lte=end_day)
        .select_related("recorded_by", "service", "fault")
        .order_by("-expense_date", "-pk")
    )
    linked_service_ids = {e.service_id for e in expenses if e.service_id}
    itemized_repair_total = sum((e.total_cost for e in expenses), ZERO)
    unlinked_service_total = sum(
        (s.cost for s in services if start_dt <= s.created_at < end_dt and s.pk not in linked_service_ids),
        ZERO,
    )
    maintenance_total = itemized_repair_total + unlinked_service_total

    # Financial Performance (earned revenue attributed to primary machine only — zero attachment duplication)
    charges = list(
        Charge.objects.filter(machine=machine, created_at__gte=start_dt, created_at__lt=end_dt)
        .select_related("request", "job")
        .order_by("-created_at", "-pk")
    )
    earned_revenue = sum((c.amount for c in charges), ZERO)
    collected_cash = (
        Receipt.objects.filter(charge__machine=machine, created_at__gte=start_dt, created_at__lt=end_dt)
        .aggregate(total=Sum("amount", default=ZERO))["total"]
    )
    outstanding = max(ZERO, earned_revenue - collected_cash)
    wages = (
        Wage.objects.filter(job__machine=machine, created_at__gte=start_dt, created_at__lt=end_dt)
        .aggregate(total=Sum("amount", default=ZERO))["total"]
    )
    total_operating_cost = fuel_cost + wages + maintenance_total
    contribution = earned_revenue - total_operating_cost
    margin_pct = (
        (contribution * Decimal("100") / earned_revenue).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        if earned_revenue > 0
        else None
    )

    # Progress toward next service
    remaining_service = (machine.due - machine.meter) if machine.due is not None else None
    progress_pct = None
    if machine.due is not None and machine.interval and machine.interval > 0:
        base = machine.last_service_meter if machine.last_service_meter is not None else (machine.due - machine.interval)
        used = max(Decimal("0"), machine.meter - base)
        progress_pct = min(100, int((used * 100) / machine.interval))

    busy = unavailable([machine.resource_id])
    op_status = "down" if machine.down else "busy" if machine.resource_id in busy else "available"

    return {
        "machine": machine,
        "op_status": op_status,
        "from_date": start_day.isoformat(),
        "to_date": end_day.isoformat(),
        "total_engine_hours": total_engine,
        "total_productive_hours": total_productive,
        "total_downtime_hours": total_downtime,
        "total_acres": total_acres,
        "remaining_service": remaining_service,
        "progress_pct": progress_pct,
        "meter_logs": meter_logs,
        "job_rows": job_rows,
        "completed_jobs_count": sum(1 for j in jobs_all if j.state == "signed"),
        "upcoming_slots": upcoming_slots,
        "fills": fills,
        "total_litres": total_litres,
        "fuel_cost": fuel_cost,
        "avg_fuel_price": avg_price,
        "orders": orders,
        "services": services,
        "alerts": alerts,
        "faults": faults,
        "affected_bookings": affected,
        "expenses": expenses,
        "charges": charges,
        "earned_revenue": earned_revenue,
        "collected_cash": collected_cash,
        "outstanding": outstanding,
        "wages": wages,
        "maintenance_total": maintenance_total,
        "total_operating_cost": total_operating_cost,
        "contribution": contribution,
        "margin_pct": margin_pct,
    }


def overview_context():
    machines = list(Machine.objects.select_related("resource", "resource__equipment_type").order_by("resource__code"))
    busy = unavailable([m.resource_id for m in machines])
    for m in machines:
        sync_alerts(m)
    parts = list(Part.objects.filter(active=True).annotate(balance=Sum("movement__delta", default=0)).order_by("sku"))
    low_stock_parts = []
    out_of_stock_parts = []
    total_inventory_value = ZERO
    for p in parts:
        p.status = stock_status(p.balance, p.minimum)
        total_inventory_value += Decimal(max(0, p.balance)) * p.unit_cost
        if p.status == "out_of_stock":
            out_of_stock_parts.append(p)
        elif p.status == "low_stock":
            low_stock_parts.append(p)
    alerts = list(MaintenanceAlert.objects.filter(active=True).select_related("machine__resource").order_by("-severity", "-created_at"))
    due_or_overdue = [a for a in alerts if a.kind in ("due", "overdue")]
    in_maint = set(MaintenanceOrder.objects.filter(status="in_progress").values_list("machine_id", flat=True))
    return {
        "machines": machines,
        "total_machines": len(machines),
        "available_count": sum(1 for m in machines if not m.down and m.resource_id not in busy),
        "in_operation_count": sum(1 for m in machines if not m.down and m.resource_id in busy and m.pk not in in_maint),
        "maintenance_count": len(in_maint),
        "down_count": sum(1 for m in machines if m.down),
        "due_alerts_count": sum(1 for a in alerts if a.kind == "due"),
        "overdue_alerts_count": sum(1 for a in alerts if a.kind == "overdue"),
        "alerts": alerts,
        "due_or_overdue": due_or_overdue,
        "parts": parts,
        "low_stock_parts": low_stock_parts,
        "out_of_stock_parts": out_of_stock_parts,
        "total_inventory_value": total_inventory_value,
    }
