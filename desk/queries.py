"""Read-only dispatch projections. Call only after checking D/O access."""
from datetime import datetime, time, timedelta

from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from .booking import earlier_requests
from .booking_orders import summarize_order
from .notices import key as notice_key
from .bundles import KINDS, unavailable
from .models import BookingOrder, Notice, Request, Resource, Slot, Farmer, Plot, Village, EquipmentType, Deal


def midnight(day):
    return timezone.make_aware(datetime.combine(day, time.min))


def queue():
    return Request.objects.filter(state="queued").order_by("created_at", "pk")


def default_day(today):
    if Slot.objects.filter(start__lt=midnight(today + timedelta(days=1)),
                           end__gt=midnight(today), released=None).exists():
        return today
    first = queue().filter(desired__gte=midnight(today)).order_by("desired").first()
    return timezone.localdate(first.desired) if first else today


def day_queue(day):
    return queue().filter(desired__gte=midnight(day), desired__lt=midnight(day + timedelta(days=1)))


def intake(row):
    item = {
        "id": row.pk, "version": row.version, "state": row.state,
        "channel": row.channel, "phone": row.phone, "farmer": row.farmer_id,
        "plot": row.plot_id, "crop": row.crop, "service": row.service,
        "tool_type": row.tool_type, "duration": row.duration,
        "desired": row.desired, "latest": row.latest,
        "order": row.order_id,
        "order_ref": f"ORD-{row.order_id:06d}" if row.order_id else None,
        "requested_quantity": f"{row.requested_quantity:g}" if row.requested_quantity is not None else None,
        "estimated_amount": f"{row.estimated_amount:.2f}" if row.estimated_amount is not None else None,
    }
    if row.state == "cancelled" and row.cancellation_source == "farmer":
        item.update({
            "cancellation_source": "farmer", "cancelled_at": row.cancelled_at,
            "cancelled_by": (row.cancelled_by.get_full_name() or row.cancelled_by.username)
                if row.cancelled_by_id else "Farmer",
            "cancellation_reason": row.cancellation_reason,
        })
    return item


def board(day, kind, equipment_type=None):
    resources = Resource.objects.order_by("kind", "pk")
    if kind:
        resources = resources.filter(kind=kind)
    if equipment_type:
        resources = resources.filter(Q(equipment_type_id=equipment_type) | Q(equipment_type__isnull=True, kind=equipment_type))
    occupied = Slot.objects.filter(
        released=None, resource__in=resources, end__gt=midnight(day),
        start__lt=midnight(day + timedelta(days=1)),
    ).order_by("start", "pk")
    slots = list(occupied.values("resource", "request", "start", "end", "reason"))
    busy = {slot["resource"]: "reserved" for slot in slots}
    busy.update({slot["resource"]: "leave" for slot in slots if slot["reason"] == "leave"})
    resources = list(resources.select_related("operator"))
    blocked = unavailable([u.pk for u in resources])
    active_types = set(EquipmentType.objects.filter(active=True).values_list("code", flat=True))
    items = [
        {"id": row.pk, "code": row.code, "kind": row.kind,
         "equipment_type": row.type_code,
         "operator": (row.operator.get_full_name() or row.operator.username) if row.operator_id else None,
         "status": busy.get(row.pk, "available") if row.active and row.pk not in blocked
         and (row.kind == "operator" or row.type_code in active_types)
         and (not row.operator_id or row.operator.is_active) else "inactive"}
        for row in resources
    ]
    types = list(EquipmentType.objects.order_by("position", "code").values(
        "id", "code", "name", "behavior", "position", "active", "version"))
    return {"items": items, "slots": slots, "queue": [intake(row) for row in day_queue(day)],
            "equipment_types": types, "bundles": KINDS}


def dashboard_context(day):
    monday = day - timedelta(days=day.weekday())
    counts = queue().filter(
        desired__gte=midnight(monday), desired__lt=midnight(monday + timedelta(days=7))
    ).annotate(day=TruncDate("desired")).values("day").annotate(total=Count("pk")).order_by()
    names = list(day_queue(day).select_related("farmer__village", "plot__village"))
    ranks = {}
    totals = {}
    # Identify disruptions by the notice for this exact queued revision. Older
    # rain moves and notices from previous reservations do not count.
    changes = set(Notice.objects.filter(kind="change", request__state="queued")
                  .values_list("key", flat=True))
    attention = {}
    for waiting in queue().only("id", "service", "tool_type", "parent_id", "rate", "desired", "version"):
        pk, service, subtype = waiting.pk, waiting.service, waiting.tool_type
        if notice_key(waiting, "change") in changes:
            status = "Needs reassignment"
        elif waiting.parent_id:
            status = "Awaiting rate" if not waiting.rate else "Awaiting slot"
        else:
            status = None
        if status:
            attention[pk] = {"id": pk, "day": timezone.localdate(waiting.desired),
                             "status": status, "parent": waiting.parent_id}
        key = (service, subtype)
        totals[key] = totals.get(key, 0) + 1
        ranks[pk] = totals[key]
    assignments = {}
    bookings = {}
    slots = Slot.objects.filter(released=None, request__state="reserved",
                                start__lt=midnight(day + timedelta(days=1)), end__gt=midnight(day))
    for slot in slots.select_related("request__farmer", "resource").order_by("start", "pk"):
        row = slot.request
        bookings[row.pk] = row
        entry = assignments.setdefault(row.pk, {
            **intake(row), "name": row.farmer.name, "duration": row.duration,
            "travel": row.travel, "tool_type": row.tool_type, "codes": {},
            "start": slot.start + timedelta(minutes=row.travel),
        })
        entry["codes"][slot.resource.kind] = slot.resource_id
    for pk, entry in assignments.items():
        row = bookings[pk]
        start = entry["start"]
        entry["earlier"] = [
            f"#{other} · {reason or 'fits this time now'}"
            for other, reason in earlier_requests(
                row, start, list(entry["codes"].values()), start - timedelta(minutes=row.travel),
                start + timedelta(minutes=row.duration))
        ]
    overdue = Slot.objects.filter(released=None, request__state__in=["running", "out"],
                                  end__lte=timezone.now()).order_by("request_id")

    order_ids = {row.order_id for row in names if row.order_id}
    siblings_by_order = {}
    if order_ids:
        for sib in Request.objects.filter(order_id__in=order_ids).order_by("pk"):
            siblings_by_order.setdefault(sib.order_id, []).append({
                "id": sib.pk, "service": sib.service, "state": sib.state,
                "desired": sib.desired.isoformat() if sib.desired else None,
            })

    from decimal import Decimal
    from django.db.models import Prefetch
    all_orders = list(
        BookingOrder.objects.select_related("farmer").prefetch_related(
            Prefetch("request_set", queryset=Request.objects.order_by("pk"))
        ).order_by("-created_at", "-pk")[:200]
    )
    pending_orders = []
    for o in all_orders:
        ol = list(o.request_set.all())
        if any(l.state in ("lead", "queued", "held") for l in ol):
            s = summarize_order(o, ol)
            pending_orders.append({
                "id": o.pk, "ref": s["order_ref"], "farmer": o.farmer.name,
                "line_count": s["line_count"], "status": s["status"],
                "known_subtotal": f"{s['known_subtotal']:.2f}",
            })
    all_reqs = Request.objects.all()
    pipeline = sum(
        (r.estimated_amount or Decimal("0.00")
         for r in all_reqs.filter(state__in=("lead", "queued", "held", "reserved", "running", "out"))
         if r.estimated_amount is not None),
        Decimal("0.00"),
    )
    owner_orders = {
        "total_orders": BookingOrder.objects.count(),
        "total_requests": all_reqs.count(),
        "pending_requests": all_reqs.filter(state__in=("lead", "queued", "held")).count(),
        "scheduled_requests": all_reqs.filter(state="reserved").count(),
        "completed_requests": all_reqs.filter(state="done").count(),
        "cancelled_requests": all_reqs.filter(state="cancelled").count(),
        "estimated_pipeline": f"{pipeline:.2f}",
        "pending_orders": pending_orders[:12],
    }

    return {
        "deals": list(Deal.objects.order_by("name", "pk").values("id", "name", "village_id", "service", "rate")),
        "deal_by_request": dict(queue().exclude(deal=None).values_list("id", "deal_id")),
        "held": list(Request.objects.filter(state="held").order_by("created_at", "pk")
                     .values("id", "version", "desired", "service")),
        "attention": list(attention.values()),
        "overruns": list(overdue.values_list("request_id", flat=True).distinct()),
        "assignments": list(assignments.values()),
        "villages": list(Village.objects.order_by("name").values("id", "name", "district", "factor")),
        "day": day,
        "week": {row["day"].isoformat(): row["total"] for row in counts},
        "leads": Request.objects.filter(state="lead").count(),
        "owner_orders": owner_orders,
        "labels": {row.pk: {
            "followup": attention.get(row.pk),
            "rank": ranks.get(row.pk), "arrival": row.created_at, "duration": row.duration,
            "travel": row.travel, "tool_type": row.tool_type,
            "requested_quantity": f"{row.requested_quantity:g}" if row.requested_quantity is not None else None,
            "estimated_amount": f"{row.estimated_amount:.2f}" if row.estimated_amount is not None else None,
            "order_id": row.order_id,
            "order_ref": f"ORD-{row.order_id:06d}" if row.order_id else None,
            "siblings": siblings_by_order.get(row.order_id, []),
            "name": row.farmer.name,
            "village": (row.plot or row.farmer).village.name,
            "plot": row.plot.label if row.plot else None,
        } for row in names},
    }


def staff_order_detail(order_id):
    order = BookingOrder.objects.select_related("farmer__village").filter(pk=order_id).first()
    if not order:
        return None
    lines = list(Request.objects.filter(order=order).select_related("plot", "prerequisite").order_by("pk"))
    summary = summarize_order(order, lines)
    return {
        "id": order.pk,
        "ref": summary["order_ref"],
        "status": summary["status"],
        "farmer": {"id": order.farmer_id, "name": order.farmer.name, "phone": order.phone,
                   "village": order.farmer.village.name},
        "created_at": order.created_at.isoformat(),
        "note": order.note,
        "known_subtotal": f"{summary['known_subtotal']:.2f}",
        "has_unknown": summary["has_unknown"],
        "deposit_estimate": f"{summary['deposit_estimate']:.2f}",
        "lines": [
            {
                "id": l.pk,
                "service": l.service,
                "plot": l.plot.label if l.plot else None,
                "crop": l.crop,
                "tool_type": l.tool_type,
                "quantity": f"{l.requested_quantity:g}" if l.requested_quantity is not None else None,
                "desired": l.desired.isoformat() if l.desired else None,
                "latest": l.latest.isoformat() if l.latest else None,
                "rate": f"{l.rate:.2f}" if l.rate is not None else None,
                "estimated_amount": f"{l.estimated_amount:.2f}" if l.estimated_amount is not None else None,
                "state": l.state,
            }
            for l in lines
        ],
    }


def inbox(filters, page, sort):
    rows = Request.objects.select_related("farmer", "plot", "cancelled_by")
    if term := filters.get("q"):
        rows = rows.filter(Q(phone__icontains=term) | Q(farmer__name__icontains=term)
                           | Q(plot__label__icontains=term))
    if state := filters.get("state"):
        rows = rows.filter(state=state)
    if village := filters.get("village"):
        rows = rows.filter(Q(plot__village_id=village) | Q(plot=None, farmer__village_id=village))
    start = (page - 1) * 25
    rows = list(rows.order_by(sort)[start:start + 26])
    farmers = {row.farmer_id: row.farmer for row in rows[:25] if row.farmer_id}
    plots = {row.plot_id: row.plot for row in rows[:25] if row.plot_id}
    if term and not state:
        matches = Farmer.objects.filter(Q(phone__icontains=term) | Q(name__icontains=term))
        if village:
            matches = matches.filter(village_id=village)
        directory = list(matches.order_by(sort)[start:start + 26])
        farmers.update({f.pk: f for f in directory[:25]})
        plots.update({p.pk: p for p in Plot.objects.filter(farmer_id__in=farmers)})
    else:
        directory = []
    return {
        "items": [intake(row) for row in rows[:25]],
        "farmers": [{"id": f.pk, "name": f.name, "phone": f.phone, "village": f.village_id}
                    for f in farmers.values()],
        "plots": [{"id": p.pk, "farmer": p.farmer_id, "village": p.village_id,
                   "label": p.label, "acres": str(p.acres)} for p in plots.values()],
        "page": page, "has_more": len(rows) > 25 or len(directory) > 25,
    }
