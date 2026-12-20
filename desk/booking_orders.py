"""Multi-service booking order catalogue, availability guidance, pricing and atomic submission."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Q
from django.utils import timezone

from field.models import Machine
from shared.commands import execute
from shared.errors import Problem

from .bundles import KINDS
from .catalog import business
from .models import (
    BookingOrder,
    Deal,
    EquipmentType,
    Plot,
    Request,
    Resource,
    SERVICES,
    Slot,
)
from .notices import enqueue_order_ack

ZERO = Decimal("0.00")
PAISE = Decimal("0.01")
MAX_AMOUNT = Decimal("100000000000000.00")
TOOL_DEPOSIT_PER_UNIT = Decimal("1000.00")

SERVICE_CATALOG_META = {
    "rotavator": {
        "name": "Tractor + Rotavator",
        "description": "Primary soil tillage and seedbed preparation with tractor and rotavator.",
        "unit": "hour",
        "requires_field": True,
        "requires_crop": True,
    },
    "drill": {
        "name": "Seed Drill",
        "description": "Precision sowing with tractor, seed drill attachment and operator.",
        "unit": "acre",
        "requires_field": True,
        "requires_crop": True,
    },
    "combine": {
        "name": "Combine Harvester",
        "description": "Mechanized harvesting across registered field acreage.",
        "unit": "acre",
        "requires_field": True,
        "requires_crop": True,
    },
    "reaper": {
        "name": "Straw Reaper",
        "description": "Post-harvest straw chopping and collection; rate confirmed by dispatch.",
        "unit": "acre",
        "requires_field": True,
        "requires_crop": True,
    },
    "tool": {
        "name": "Small Tools",
        "description": "Daily rental of sprayers and water pumps (₹1,000 refundable deposit per unit).",
        "unit": "day",
        "requires_field": False,
        "requires_crop": False,
    },
}

TOOL_TYPES = {
    "SPR": "Sprayer",
    "PMP": "Water pump",
}


def q2(value):
    return Decimal(value).quantize(PAISE, rounding=ROUND_HALF_UP)


def active_service_catalogue(farmer=None):
    """Return only active catalogue services backed by active equipment types and resources."""
    rates = business()
    active_type_behaviors = set(
        EquipmentType.objects.filter(active=True).values_list("behavior", flat=True)
    )
    active_resource_kinds = set(
        Resource.objects.filter(active=True).values_list("kind", flat=True)
    )
    active_behaviors = active_type_behaviors & active_resource_kinds

    deals_by_service = {}
    if farmer is not None:
        for d in Deal.objects.filter(village_id=farmer.village_id).order_by("-pk"):
            deals_by_service.setdefault(d.service, d)

    active_tool_codes = list(
        Resource.objects.filter(active=True, kind="tool").values_list("code", flat=True)
    )
    available_tools = [
        {"code": code, "name": label, "count": sum(1 for c in active_tool_codes if c.startswith(code))}
        for code, label in TOOL_TYPES.items()
        if any(c.startswith(code) for c in active_tool_codes)
    ]

    services = []
    for key in SERVICES:
        if key not in SERVICE_CATALOG_META or key not in active_behaviors:
            continue
        # Ensure all required bundle kinds have at least one active resource
        required_kinds = KINDS[key]
        if not all(k in active_resource_kinds for k in required_kinds):
            continue
        if key == "tool" and not available_tools:
            continue

        meta = SERVICE_CATALOG_META[key]
        deal = deals_by_service.get(key)
        base_rate = getattr(rates, key, None)
        indicative_rate = deal.rate if deal else (Decimal(base_rate) if base_rate is not None else None)
        guidance = availability_guidance(key)
        services.append({
            "key": key,
            "name": meta["name"],
            "description": meta["description"],
            "unit": meta["unit"],
            "requires_field": meta["requires_field"],
            "requires_crop": meta["requires_crop"],
            "rate": f"{q2(indicative_rate):.2f}" if indicative_rate is not None else None,
            "deal_name": deal.name if deal else None,
            "availability": guidance["label"],
            "availability_code": guidance["code"],
            "tool_types": available_tools if key == "tool" else [],
        })
    return services


def availability_guidance(service, desired=None, latest=None, tool_type=None, quantity=1):
    """Advisory availability guidance (never a guaranteed reservation).

    Checks compatible machinery, required attachments, operators, maintenance/down flags,
    existing slots/leaves, and tool inventory.
    """
    if service not in KINDS:
        return {"code": "unavailable", "label": "Currently unavailable"}

    required_kinds = KINDS[service]
    active_type_codes = set(EquipmentType.objects.filter(active=True).values_list("code", flat=True))
    down_resource_ids = set(Machine.objects.filter(down=True).values_list("resource_id", flat=True))

    overlapping_ids = set()
    if desired is not None and latest is not None and latest > desired:
        overlapping_ids = set(
            Slot.objects.filter(released=None, start__lt=latest, end__gt=desired).values_list("resource_id", flat=True)
        )

    bottleneck_free = None
    any_down = False
    for kind in required_kinds:
        qs = Resource.objects.filter(kind=kind, active=True)
        if kind != "operator":
            qs = qs.filter(Q(equipment_type_id__in=active_type_codes) | Q(equipment_type__isnull=True))
        if service == "tool" and tool_type:
            qs = qs.filter(code__startswith=tool_type)
        all_ids = list(qs.values_list("id", flat=True))
        if not all_ids:
            return {"code": "unavailable", "label": "Currently unavailable"}
        non_down = [rid for rid in all_ids if rid not in down_resource_ids]
        if not non_down:
            any_down = True
        free_ids = [rid for rid in non_down if rid not in overlapping_ids]
        free_count = len(free_ids)
        needed = int(quantity) if service == "tool" else 1
        if free_count < needed:
            if any_down or len(non_down) < len(all_ids):
                return {"code": "maintenance", "label": "Maintenance or breakdown restrictions"}
            return {"code": "unavailable", "label": "Currently unavailable"}
        bottleneck_free = free_count if bottleneck_free is None else min(bottleneck_free, free_count)

    if desired is None or latest is None:
        return {"code": "to_confirm", "label": "Availability to be confirmed"}
    if bottleneck_free is not None and bottleneck_free <= 1:
        return {"code": "limited", "label": "Limited availability"}
    return {"code": "potentially_available", "label": "Potentially available"}


def compute_line_estimate(*, service, quantity, duration, rate):
    """Pure authoritative Decimal estimate calculation."""
    if rate is None:
        return None
    rate_dec = q2(rate)
    if service == "tool":
        days = Decimal(duration) / Decimal(1440)
        estimate = q2(Decimal(quantity) * days * rate_dec)
    else:
        estimate = q2(Decimal(quantity) * rate_dec)
    if estimate >= MAX_AMOUNT:
        raise Problem(422, "invalid_amount", "Estimated amount exceeds supported range.")
    return estimate


def derive_order_status(lines):
    """Deterministic derived order status from child Request lifecycle states."""
    if not lines:
        return "Submitted"
    states = [line.state for line in lines]
    unique = set(states)
    if unique == {"cancelled"}:
        return "Cancelled"
    if unique == {"done"}:
        return "Completed"
    if unique <= {"done", "cancelled"}:
        return "Partially completed"
    if "running" in unique or "out" in unique:
        return "In progress"
    if "done" in unique:
        return "Partially completed"
    if all(s == "reserved" for s in states if s != "cancelled") and "reserved" in unique:
        return "Scheduled"
    if "reserved" in unique:
        return "Partially scheduled"
    if "cancelled" in unique:
        return "Partially cancelled"
    if "queued" in unique or "held" in unique:
        return "Awaiting assignment"
    return "Submitted"


def summarize_order(order, lines):
    """Compute order-level presentation summary without mutating or inventing billing facts."""
    active_lines = [line for line in lines if line.state != "cancelled"]
    known_subtotal = sum((line.estimated_amount or ZERO for line in active_lines), ZERO)
    original_subtotal = sum((line.estimated_amount or ZERO for line in lines), ZERO)
    has_unknown = any(line.estimated_amount is None for line in active_lines)
    deposit_estimate = sum(
        (Decimal(int(line.requested_quantity or 1)) * TOOL_DEPOSIT_PER_UNIT
         for line in active_lines if line.service == "tool"),
        ZERO,
    )
    desired_dates = [timezone.localdate(l.desired) for l in lines if l.desired]
    services = []
    for l in lines:
        label = SERVICE_CATALOG_META.get(l.service, {}).get("name", (l.service or "Service").title())
        if label not in services:
            services.append(label)
    return {
        "order": order,
        "order_ref": f"ORD-{order.pk:06d}",
        "status": derive_order_status(lines),
        "line_count": len(lines),
        "active_count": len(active_lines),
        "known_subtotal": q2(known_subtotal),
        "original_subtotal": q2(original_subtotal),
        "has_unknown": has_unknown,
        "deposit_estimate": q2(deposit_estimate),
        "services_summary": ", ".join(services) or "—",
        "min_date": min(desired_dates) if desired_dates else None,
        "max_date": max(desired_dates) if desired_dates else None,
    }


def parse_line_payload(raw_lines, farmer, active_catalogue):
    """Validate and normalize all multi-service order lines on the server."""
    if not isinstance(raw_lines, list) or not 1 <= len(raw_lines) <= 20:
        raise Problem(422, "invalid_order", "Add between 1 and 20 service lines to submit an order.")

    catalogue_map = {item["key"]: item for item in active_catalogue}
    farmer_plots = {p.pk: p for p in Plot.objects.filter(farmer=farmer).select_related("village")}
    now = timezone.now()
    rates = business()
    parsed = []

    for idx, raw in enumerate(raw_lines, start=1):
        if not isinstance(raw, dict):
            raise Problem(400, "malformed", f"Line {idx}: invalid line payload.")
        service = (raw.get("service") or "").strip()
        if service not in catalogue_map:
            raise Problem(422, "invalid_service", f"Line {idx}: selected service is unavailable.", {"line": str(idx)})

        try:
            quantity = Decimal(str(raw.get("quantity", "")).strip())
        except Exception:
            raise Problem(422, "invalid_quantity", f"Line {idx}: enter a valid positive quantity.", {"line": str(idx)}) from None
        if not quantity.is_finite() or quantity <= 0:
            raise Problem(422, "invalid_quantity", f"Line {idx}: quantity must be greater than zero.", {"line": str(idx)})

        plot = None
        crop = None
        tool_type = None
        if service == "tool":
            tool_type = (raw.get("tool_type") or "").strip()
            valid_tools = {t["code"] for t in catalogue_map["tool"]["tool_types"]}
            if tool_type not in valid_tools:
                raise Problem(422, "invalid_tool", f"Line {idx}: select an available tool category.", {"line": str(idx)})
            if quantity != quantity.to_integral_value() or quantity > 50:
                raise Problem(422, "invalid_quantity", f"Line {idx}: enter a whole number of tools (1–50).", {"line": str(idx)})
            try:
                days = int(raw.get("days") or 0)
                if not days and raw.get("duration"):
                    dur_val = int(raw["duration"])
                    if dur_val % 1440 != 0:
                        raise ValueError
                    days = dur_val // 1440
            except (TypeError, ValueError):
                raise Problem(422, "invalid_duration", f"Line {idx}: enter whole rental days (1–30).", {"line": str(idx)}) from None
            if not 1 <= days <= 30:
                raise Problem(422, "invalid_duration", f"Line {idx}: rental days must be between 1 and 30.", {"line": str(idx)})
            duration = days * 1440
        else:
            raw_plot = raw.get("plot")
            try:
                plot_id = int(raw_plot)
            except (TypeError, ValueError):
                raise Problem(422, "invalid_plot", f"Line {idx}: select one of your registered fields.", {"line": str(idx)}) from None
            plot = farmer_plots.get(plot_id)
            if not plot:
                raise Problem(404, "not_found", f"Line {idx}: selected field is unavailable.", {"line": str(idx)})
            crop = (raw.get("crop") or "").strip()
            if not crop or len(crop) > 255:
                raise Problem(422, "invalid_crop", f"Line {idx}: enter the crop for this field.", {"line": str(idx)})

            if service in ("drill", "combine", "reaper"):
                if quantity > plot.acres:
                    raise Problem(
                        422,
                        "invalid_quantity",
                        f"Line {idx}: requested acreage ({quantity:g} ac) exceeds {plot.label} ({plot.acres:g} ac).",
                        {"line": str(idx)},
                    )
                try:
                    duration = int(raw.get("duration") or 120)
                except (TypeError, ValueError):
                    raise Problem(422, "invalid_duration", f"Line {idx}: enter a valid duration in minutes.", {"line": str(idx)}) from None
                if not 1 <= duration <= 43200:
                    raise Problem(422, "invalid_duration", f"Line {idx}: duration must be 1–43200 minutes.", {"line": str(idx)})
            else:
                # rotavator (hourly)
                duration = int((quantity * Decimal(60)).to_integral_value(rounding=ROUND_HALF_UP))
                if not 1 <= duration <= 43200:
                    raise Problem(422, "invalid_duration", f"Line {idx}: operating hours must be between 0.5 and 720.", {"line": str(idx)})

        desired_raw = raw.get("desired")
        latest_raw = raw.get("latest")
        if desired_raw:
            try:
                desired = datetime.fromisoformat(str(desired_raw))
                if timezone.is_naive(desired):
                    desired = timezone.make_aware(desired, timezone.get_current_timezone())
            except (TypeError, ValueError):
                raise Problem(422, "invalid_date", f"Line {idx}: enter a valid preferred date and time.", {"line": str(idx)}) from None
        elif raw.get("service_date"):
            try:
                s_date = date.fromisoformat(str(raw["service_date"]))
                s_time_raw = (raw.get("preferred_time") or "08:00").strip()
                s_time = time.fromisoformat(s_time_raw)
                desired = timezone.make_aware(datetime.combine(s_date, s_time), timezone.get_current_timezone())
            except (TypeError, ValueError):
                raise Problem(422, "invalid_date", f"Line {idx}: enter a valid preferred date and time.", {"line": str(idx)}) from None
        else:
            raise Problem(422, "invalid_date", f"Line {idx}: select a preferred date and time.", {"line": str(idx)})

        if desired < now - timedelta(minutes=5):
            raise Problem(422, "invalid_date", f"Line {idx}: preferred date and time must be in the future.", {"line": str(idx)})

        if latest_raw:
            try:
                latest = datetime.fromisoformat(str(latest_raw))
                if timezone.is_naive(latest):
                    latest = timezone.make_aware(latest, timezone.get_current_timezone())
            except (TypeError, ValueError):
                raise Problem(422, "invalid_date", f"Line {idx}: enter a valid latest finish date and time.", {"line": str(idx)}) from None
        else:
            latest = desired + timedelta(minutes=max(duration + 180, 360))

        if latest <= desired:
            raise Problem(422, "invalid_date", f"Line {idx}: end window must be after preferred start.", {"line": str(idx)})

        alt_date = None
        if raw.get("alternative_date"):
            try:
                alt_date = date.fromisoformat(str(raw["alternative_date"]))
            except (TypeError, ValueError):
                raise Problem(422, "invalid_date", f"Line {idx}: invalid alternate date.", {"line": str(idx)}) from None

        note = (raw.get("note") or "").strip()
        if len(note) > 255:
            raise Problem(422, "invalid_note", f"Line {idx}: instructions must be 255 characters or fewer.", {"line": str(idx)})

        prereq_idx = raw.get("prerequisite_index")
        if prereq_idx not in (None, ""):
            try:
                prereq_idx = int(prereq_idx)
            except (TypeError, ValueError):
                raise Problem(422, "invalid_prerequisite", f"Line {idx}: invalid prerequisite line reference.") from None
            if not 0 <= prereq_idx < idx - 1:
                raise Problem(422, "invalid_prerequisite", f"Line {idx}: prerequisite must reference an earlier line in this order.")
        else:
            prereq_idx = None

        # Authoritative server-side indicative rate (never trust client rate/estimate)
        village_id = plot.village_id if plot else farmer.village_id
        deal = Deal.objects.filter(village_id=village_id, service=service).order_by("-pk").first()
        if deal:
            indicative_rate = deal.rate
        elif service == "reaper":
            indicative_rate = None
        else:
            indicative_rate = Decimal(getattr(rates, service))

        estimate = compute_line_estimate(
            service=service, quantity=quantity, duration=duration, rate=indicative_rate
        )
        parsed.append({
            "service": service,
            "plot_id": plot.pk if plot else None,
            "crop": crop,
            "tool_type": tool_type,
            "desired": desired,
            "latest": latest,
            "duration": duration,
            "quantity": quantity,
            "estimate": estimate,
            "alternative_date": alt_date,
            "note": note,
            "prerequisite_index": prereq_idx,
            "deal_id": deal.pk if deal else None,
        })
    return parsed


def create_booking_order(*, actor_id, farmer, token, raw_lines, order_note=""):
    """Atomically create one BookingOrder and all child Request lines under the write gate."""
    from .farmer_views import portal_farmer

    active_catalogue = active_service_catalogue(farmer)
    lines = parse_line_payload(raw_lines, farmer, active_catalogue)
    cleaned_note = (order_note or "").strip()[:1000]

    canonical_payload = {
        "note": cleaned_note,
        "lines": [
            {
                "service": l["service"],
                "plot": l["plot_id"],
                "crop": l["crop"],
                "tool_type": l["tool_type"],
                "desired": l["desired"].isoformat(),
                "latest": l["latest"].isoformat(),
                "duration": l["duration"],
                "quantity": str(l["quantity"]),
                "alternative_date": l["alternative_date"].isoformat() if l["alternative_date"] else None,
                "note": l["note"],
                "prerequisite_index": l["prerequisite_index"],
            }
            for l in lines
        ],
    }

    def apply(actor, target):
        order = BookingOrder.objects.create(
            farmer=target,
            phone=target.phone,
            channel="portal",
            note=cleaned_note,
            submitted_by=actor,
        )
        created_lines = []
        for item in lines:
            prereq = created_lines[item["prerequisite_index"]] if item["prerequisite_index"] is not None else None
            req = Request.objects.create(
                order=order,
                farmer=target,
                phone=target.phone,
                channel="portal",
                service=item["service"],
                plot_id=item["plot_id"],
                crop=item["crop"],
                tool_type=item["tool_type"],
                desired=item["desired"],
                latest=item["latest"],
                duration=item["duration"],
                note=item["note"],
                requested_quantity=item["quantity"],
                estimated_amount=item["estimate"],
                alternative_date=item["alternative_date"],
                prerequisite=prereq,
                deal_id=item["deal_id"],
            )
            created_lines.append(req)
        enqueue_order_ack(order, created_lines)
        return order.pk, "submitted"

    ack = execute(
        actor_id=actor_id,
        roles={"Farmer"},
        token=token,
        action="portal_booking_order",
        subject=f"farmer:{farmer.pk}",
        payload=canonical_payload,
        scope=portal_farmer,
        apply=apply,
    )
    BookingOrder.objects.filter(pk=ack["id"], event_id__isnull=True).update(event_id=ack["event"])
    return ack
