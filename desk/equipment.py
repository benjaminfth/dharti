"""Equipment dispatch, return tracking, and facility availability projections."""
from datetime import datetime
from uuid import UUID

from django.db.models import Max, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from field.models import Job, Loan, Machine
from shared.commands import check_version, execute
from shared.errors import Problem
from .models import EquipmentCustody, EquipmentType, Request, Resource, Slot

STATUS_LABELS = {
    "available": "Available",
    "reserved": "Reserved",
    "dispatched": "Dispatched / Taken",
    "in_use": "In Use",
    "overdue": "Overdue / Not Returned",
    "returned": "Returned",
    "down": "Maintenance / Down",
    "inactive": "Inactive",
}


def _compact_time(dt):
    local_dt = timezone.localtime(dt)
    hour24 = local_dt.hour
    minute = local_dt.minute
    period = "pm" if hour24 >= 12 else "am"
    hour12 = hour24 % 12 or 12
    return f"{hour12}:{minute:02d}{period}" if minute else f"{hour12}{period}"


def _slot_range(start, end, today):
    local_start = timezone.localtime(start)
    local_end = timezone.localtime(end)
    if local_start.date() == today and local_end.date() == today:
        return f"{_compact_time(local_start)}–{_compact_time(local_end)}"
    if local_start.date() == local_end.date():
        return f"{local_start.strftime('%d %b')} {_compact_time(local_start)}–{_compact_time(local_end)}"
    return f"{local_start.strftime('%d %b')} {_compact_time(local_start)}–{local_end.strftime('%d %b')} {_compact_time(local_end)}"


def parse_note(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise Problem(400, "malformed", "Notes must be text.")
    text = value.strip()
    if len(text) > 255:
        raise Problem(422, "invalid_measurement", "Keep notes under 255 characters.")
    return text


def parse_expected(raw, default):
    if raw in (None, ""):
        return default
    if not isinstance(raw, str):
        raise Problem(400, "malformed", "Choose a valid expected return time.")
    parsed = parse_datetime(raw.strip())
    if parsed is None:
        raise Problem(422, "invalid_measurement", "Choose a valid expected return time.")
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    if not 2 <= parsed.year <= 9998:
        raise Problem(422, "invalid_measurement", "Choose a valid expected return time.")
    return parsed


def display_status(custody, now):
    if custody.returned_at is not None:
        return "returned"
    if now > custody.expected_return_at:
        return "overdue"
    if custody.status == "in_use" or custody.request.state == "running":
        return "in_use"
    return "dispatched"


def operator_for_request(request_id):
    slot = (
        Slot.objects.filter(request_id=request_id, reason="booking", resource__kind="operator")
        .select_related("resource__operator")
        .order_by("released", "-id")
        .first()
    )
    return slot.resource.operator if slot and slot.resource.operator_id else None


def dispatch_equipment(*, actor_id, token, payload):
    if not isinstance(payload, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    request_id = payload.get("request_id")
    resource_id = payload.get("resource_id")
    if type(request_id) is not int or request_id < 1 or type(resource_id) is not int or resource_id < 1:
        raise Problem(400, "malformed", "Select a valid request and equipment unit.")
    note = parse_note(payload.get("note", ""))
    raw_expected = payload.get("expected_return_at")

    def scope(actor):
        return Request.objects.filter(pk=request_id).first()

    def apply(actor, booking):
        if booking.state not in ("reserved", "running", "done"):
            raise Problem(409, "already_closed", "Only reserved or active bookings can be dispatched.")
        resource = Resource.objects.filter(pk=resource_id).first()
        if not resource or resource.kind == "operator":
            raise Problem(404, "not_found", "Equipment unit not found.")
        if resource.kind == "tool":
            raise Problem(422, "invalid_measurement", "Use the Tool counter to check out small tools with a deposit.")
        if not resource.active:
            raise Problem(409, "slot_taken", "This equipment unit is inactive.")
        if Machine.objects.filter(resource=resource, down=True).exists():
            raise Problem(409, "slot_taken", "This equipment unit is currently marked down for maintenance.")

        if booking.state in ("reserved", "running"):
            slot = Slot.objects.filter(
                request=booking, resource=resource, reason="booking", released=None,
            ).first()
        else:
            slot = Slot.objects.filter(
                request=booking, resource=resource, reason="booking",
            ).order_by("-released", "-id").first()
        if not slot:
            raise Problem(409, "slot_taken", "This equipment is not assigned to that request.")

        if EquipmentCustody.objects.filter(request=booking, resource=resource).exists():
            raise Problem(409, "already_closed", "This equipment has already been recorded for this request.")
        if EquipmentCustody.objects.filter(resource=resource, returned_at=None).exists():
            raise Problem(409, "slot_taken", "This equipment is still out on another dispatch and has not been returned.")

        now = timezone.now()
        expected = parse_expected(raw_expected, slot.end)
        if expected < now and booking.state == "reserved":
            # Allow retroactive logging when testing past/overdue slots without blocking dispatcher.
            pass
        operator = operator_for_request(booking.pk)
        status = "in_use" if booking.state == "running" else "dispatched"
        record = EquipmentCustody.objects.create(
            resource=resource,
            request=booking,
            operator=operator,
            status=status,
            dispatched_at=now,
            expected_return_at=expected,
            dispatch_note=note,
            dispatched_by=actor,
        )
        return record.pk, status

    return execute(
        actor_id=actor_id,
        roles="DO",
        token=token,
        action="equipment_dispatch",
        subject=f"request:{request_id}:resource:{resource_id}",
        payload={"request_id": request_id, "resource_id": resource_id, "note": note, "expected_return_at": raw_expected or ""},
        scope=scope,
        apply=apply,
    )


def update_equipment_status(*, actor_id, custody_id, token, payload):
    if not isinstance(payload, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    version = payload.get("version")
    target_status = payload.get("status")
    if type(version) is not int or version < 1 or target_status not in ("dispatched", "in_use"):
        raise Problem(400, "malformed", "Provide a valid version and status.")

    def scope(actor):
        return EquipmentCustody.objects.select_related("request", "resource").filter(pk=custody_id).first()

    def apply(actor, record):
        check_version(record, version)
        if record.returned_at is not None:
            raise Problem(409, "already_closed", "Returned equipment cannot be changed back to out.")
        if target_status == "dispatched" and record.request.state == "running":
            raise Problem(409, "already_closed", "An operator job is actively running with this equipment.")
        record.status = target_status
        record.version += 1
        record.save(update_fields=["status", "version"])
        return record.pk, target_status

    return execute(
        actor_id=actor_id,
        roles="DO",
        token=token,
        action="equipment_status",
        subject=f"custody:{custody_id}",
        payload={"version": version, "status": target_status},
        scope=scope,
        apply=apply,
    )


def return_equipment(*, actor_id, custody_id, token, payload):
    if not isinstance(payload, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    version = payload.get("version")
    if type(version) is not int or version < 1:
        raise Problem(400, "malformed", "Provide a valid record version.")
    note = parse_note(payload.get("note", ""))

    def scope(actor):
        return EquipmentCustody.objects.select_related("request", "resource").filter(pk=custody_id).first()

    def apply(actor, record):
        check_version(record, version)
        if record.returned_at is not None:
            raise Problem(409, "already_closed", "This equipment has already been marked returned.")
        if record.request.state == "running":
            raise Problem(
                409,
                "already_closed",
                "Wait until the operator completes or stops the active field job before marking equipment returned.",
            )
        now = timezone.now()
        record.status = "returned"
        record.returned_at = now
        record.returned_by = actor
        record.return_note = note
        record.version += 1
        record.save(update_fields=["status", "returned_at", "returned_by", "return_note", "version"])
        return record.pk, "returned"

    return execute(
        actor_id=actor_id,
        roles="DO",
        token=token,
        action="equipment_return",
        subject=f"custody:{custody_id}",
        payload={"version": version, "note": note},
        scope=scope,
        apply=apply,
    )


def tracking_context(*, status_filter="", query=""):
    now = timezone.now()
    today = timezone.localdate(now)
    term = (query or "").strip()

    type_names = dict(EquipmentType.objects.values_list("code", "name"))
    active_types = set(EquipmentType.objects.filter(active=True).values_list("code", flat=True))
    down_ids = set(Machine.objects.filter(down=True).values_list("resource_id", flat=True))

    # Active & historical equipment custody records (non-tool equipment)
    custody_qs = EquipmentCustody.objects.select_related(
        "resource", "request__farmer", "request__plot__village",
        "operator", "dispatched_by", "returned_by",
    ).order_by("-dispatched_at", "-pk")
    custody_all = list(custody_qs)

    open_custody_by_resource = {}
    recorded_pairs = set()
    active_records = []
    history_records = []

    for rec in custody_all:
        recorded_pairs.add((rec.request_id, rec.resource_id))
        state = display_status(rec, now)
        if rec.returned_at is None:
            open_custody_by_resource[rec.resource_id] = (rec, state)
        row = {
            "id": rec.pk,
            "version": rec.version,
            "kind": "equipment",
            "resource_id": rec.resource_id,
            "code": rec.resource.code,
            "equipment_type": type_names.get(rec.resource.type_code, rec.resource.kind.capitalize()),
            "request_id": rec.request_id,
            "request_state": rec.request.state,
            "farmer": rec.request.farmer.name if rec.request.farmer_id else f"Request #{rec.request_id}",
            "village": (rec.request.plot or rec.request.farmer).village.name if (rec.request.plot_id or rec.request.farmer_id) else "—",
            "operator": (rec.operator.get_full_name() or rec.operator.username) if rec.operator_id else "—",
            "status": state,
            "status_label": STATUS_LABELS[state],
            "dispatched_at": rec.dispatched_at,
            "expected_return_at": rec.expected_return_at,
            "returned_at": rec.returned_at,
            "dispatched_by": rec.dispatched_by.username,
            "returned_by": rec.returned_by.username if rec.returned_by_id else None,
            "dispatch_note": rec.dispatch_note,
            "return_note": rec.return_note,
            "can_return": rec.returned_at is None and rec.request.state != "running",
            "can_mark_in_use": rec.returned_at is None and state == "dispatched",
            "can_mark_dispatched": rec.returned_at is None and state == "in_use" and rec.request.state != "running",
        }
        history_records.append(row)
        if rec.returned_at is None:
            active_records.append(row)

    # Reserved non-tool equipment not yet dispatched from the facility
    reserved_slots = list(
        Slot.objects.filter(
            released=None,
            reason="booking",
            request__state__in=("reserved", "running"),
        )
        .exclude(resource__kind__in=("operator", "tool"))
        .select_related("resource", "request__farmer", "request__plot__village")
        .order_by("start", "pk")
    )
    reserved_request_ids = {s.request_id for s in reserved_slots}
    operators_by_request = {}
    if reserved_request_ids:
        for op_slot in Slot.objects.filter(
            request_id__in=reserved_request_ids, reason="booking", resource__kind="operator", released=None,
        ).select_related("resource__operator"):
            if op_slot.resource.operator_id:
                operators_by_request[op_slot.request_id] = (
                    op_slot.resource.operator.get_full_name() or op_slot.resource.operator.username
                )

    pending_dispatch = []
    for slot in reserved_slots:
        if (slot.request_id, slot.resource_id) in recorded_pairs:
            continue
        blocked_by = open_custody_by_resource.get(slot.resource_id)
        state = "in_use" if slot.request.state == "running" else "reserved"
        pending_dispatch.append({
            "slot_id": slot.pk,
            "resource_id": slot.resource_id,
            "code": slot.resource.code,
            "equipment_type": type_names.get(slot.resource.type_code, slot.resource.kind.capitalize()),
            "request_id": slot.request_id,
            "request_state": slot.request.state,
            "farmer": slot.request.farmer.name if slot.request.farmer_id else f"Request #{slot.request_id}",
            "village": (slot.request.plot or slot.request.farmer).village.name if (slot.request.plot_id or slot.request.farmer_id) else "—",
            "operator": operators_by_request.get(slot.request_id, "—"),
            "start": slot.start,
            "end": slot.end,
            "expected_return_local": timezone.localtime(slot.end).strftime("%Y-%m-%dT%H:%M"),
            "status": state,
            "status_label": STATUS_LABELS[state],
            "blocked": blocked_by is not None or slot.resource_id in down_ids or not slot.resource.active,
            "blocked_reason": (
                f"Currently out on Request #{blocked_by[0].request_id}" if blocked_by
                else "Marked down for maintenance" if slot.resource_id in down_ids
                else "Unit inactive" if not slot.resource.active
                else ""
            ),
        })

    # Include Tool Loans for complete facility visibility (read-only link to /tools/)
    loans = list(
        Loan.objects.select_related("machine__resource", "request__farmer__village")
        .order_by("-issued", "-pk")[:100]
    )
    open_loan_by_resource = {}
    tool_history = []
    for loan in loans:
        res = loan.machine.resource
        if loan.returned is None:
            state = "overdue" if loan.due < today else "dispatched"
            open_loan_by_resource[res.pk] = (loan, state)
        else:
            state = "returned"
        tool_history.append({
            "id": loan.pk,
            "kind": "tool",
            "resource_id": res.pk,
            "code": res.code,
            "equipment_type": "Tool loan",
            "request_id": loan.request_id,
            "farmer": loan.request.farmer.name if loan.request.farmer_id else f"Request #{loan.request_id}",
            "village": loan.request.farmer.village.name if loan.request.farmer_id else "—",
            "operator": "—",
            "status": state,
            "status_label": STATUS_LABELS[state],
            "dispatched_at": loan.issued,
            "expected_return_at": loan.due,
            "returned_at": loan.returned,
            "dispatch_note": loan.out_condition,
            "return_note": loan.in_condition or "",
        })

    # Build Fleet / Facility Availability list for all physical equipment (available NOW)
    resources = list(Resource.objects.exclude(kind="operator").select_related("equipment_type").order_by("kind", "code"))
    running_job_resources = set()
    for mid, aid in Job.objects.filter(state="running").values_list("machine__resource_id", "attachment_id"):
        if mid:
            running_job_resources.add(mid)
        if aid:
            running_job_resources.add(aid)

    now_slots = {}
    next_slots = {}
    for slot in (
        Slot.objects.filter(
            released=None,
            reason="booking",
            request__state__in=("reserved", "running"),
            end__gt=now,
        )
        .exclude(resource__kind="operator")
        .select_related("request__farmer")
        .order_by("start", "pk")
    ):
        if (slot.request_id, slot.resource_id) in recorded_pairs:
            continue
        if slot.start <= now < slot.end:
            now_slots.setdefault(slot.resource_id, slot)
        elif slot.start > now:
            next_slots.setdefault(slot.resource_id, slot)

    fleet_status = []
    for res in resources:
        holder = None
        note = ""
        if not res.active or (res.type_code and res.type_code not in active_types):
            state = "inactive"
        elif res.pk in down_ids:
            state = "down"
        elif res.pk in open_custody_by_resource:
            rec, state = open_custody_by_resource[res.pk]
            holder = f"Request #{rec.request_id} · {rec.request.farmer.name}"
            note = f"Expected {timezone.localtime(rec.expected_return_at).strftime('%d %b %Y, %I:%M %p')}"
        elif res.pk in open_loan_by_resource:
            loan, state = open_loan_by_resource[res.pk]
            holder = f"Loan #{loan.pk} · {loan.request.farmer.name}"
            note = f"Due {loan.due.strftime('%d %b %Y')}"
        elif res.pk in running_job_resources:
            state = "in_use"
            note = "Active field job"
        elif res.pk in now_slots:
            slot = now_slots[res.pk]
            state = "reserved"
            farmer_name = slot.request.farmer.name if slot.request_id and slot.request.farmer_id else f"Request #{slot.request_id}"
            holder = f"Request #{slot.request_id} · {farmer_name}"
            note = f"Booked {_slot_range(slot.start, slot.end, today)}"
        else:
            state = "available"
            if res.pk in next_slots:
                nxt = next_slots[res.pk]
                note = f"Next booking {_slot_range(nxt.start, nxt.end, today)} (#{nxt.request_id})"
        fleet_status.append({
            "id": res.pk,
            "code": res.code,
            "kind": res.kind,
            "equipment_type": type_names.get(res.type_code, res.kind.capitalize()),
            "status": state,
            "status_label": STATUS_LABELS[state],
            "holder": holder,
            "note": note,
            "is_available": state == "available",
        })

    # Apply search & status filter
    def matches(item):
        if status_filter and item["status"] != status_filter:
            return False
        if not term:
            return True
        hay = " ".join([
            str(item.get("code", "")),
            str(item.get("equipment_type", "")),
            str(item.get("farmer", "")),
            str(item.get("operator", "")),
            str(item.get("village", "")),
            f"#{item.get('request_id', '')}",
        ]).lower()
        return term.lower() in hay

    counts = {
        "reserved": sum(1 for r in pending_dispatch if r["status"] == "reserved")
        + sum(1 for r in fleet_status if r["status"] == "reserved" and r["kind"] == "tool"),
        "dispatched": sum(1 for r in active_records if r["status"] == "dispatched")
        + sum(1 for r in tool_history if r["status"] == "dispatched"),
        "in_use": sum(1 for r in active_records if r["status"] == "in_use"),
        "overdue": sum(1 for r in active_records if r["status"] == "overdue")
        + sum(1 for r in tool_history if r["status"] == "overdue"),
        "returned": sum(1 for r in history_records if r["status"] == "returned")
        + sum(1 for r in tool_history if r["status"] == "returned"),
        "available": sum(1 for r in fleet_status if r["status"] == "available"),
        "total_units": len(fleet_status),
    }

    return {
        "counts": counts,
        "status_filter": status_filter,
        "q": term,
        "pending_dispatch": [r for r in pending_dispatch if matches(r)],
        "active_records": [r for r in active_records if matches(r)],
        "history_records": [r for r in history_records if matches(r)][:100],
        "tool_history": [r for r in tool_history if matches(r)],
        "fleet_status": [r for r in fleet_status if matches(r)],
        "statuses": [
            ("reserved", "Reserved"),
            ("dispatched", "Dispatched / Taken"),
            ("in_use", "In Use"),
            ("overdue", "Overdue / Not Returned"),
            ("returned", "Returned"),
        ],
    }
