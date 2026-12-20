"""Read-only dispatch projections. Call only after checking D/O access."""
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, F, Max, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from .booking import earlier_requests
from .booking_orders import summarize_order
from .catalog import equipment_types
from .notices import key as notice_key
from .bundles import KINDS, bundles_map, unavailable
from .models import (
    BookingOrder, CompletionConfirmation, Deal, EquipmentCustody, EquipmentType, Farmer,
    FarmerIssue, FarmerRegistration, Notice, Plot, Request, Resource, Slot, Village,
)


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
    types = equipment_types()
    day_queued = [] if day < timezone.localdate() else list(day_queue(day))
    extra_services = {row.service for row in day_queued} | {
        row.request.service for row in occupied.select_related("request") if row.request_id
    }
    queue_rows = [intake(row) for row in day_queued]
    return {"items": items, "slots": slots, "queue": queue_rows,
            "equipment_types": types, "bundles": bundles_map(extra_services)}


def slots_for_requests(*, day=None, request_ids=None):
    """Return active or completion-time booking slots grouped by request ID."""
    qs = Slot.objects.filter(
        reason="booking",
        request__state__in=("reserved", "running", "out", "done"),
    )
    if day is not None:
        qs = qs.filter(start__lt=midnight(day + timedelta(days=1)), end__gt=midnight(day))
    if request_ids is not None:
        qs = qs.filter(request_id__in=request_ids)
    slots = list(qs.select_related(
        "request__farmer__village", "request__plot__village", "resource"
    ).order_by("start", "pk"))
    done_ids = {s.request_id for s in slots if s.request.state == "done"}
    latest_release = {}
    if done_ids:
        latest_release = dict(
            Slot.objects.filter(request_id__in=done_ids, reason="booking")
            .values("request_id").annotate(last=Max("released")).values_list("request_id", "last")
        )
    grouped = {}
    for slot in slots:
        req = slot.request
        if req.state in ("reserved", "running", "out"):
            if slot.released is not None:
                continue
        elif slot.released != latest_release.get(req.pk):
            continue
        grouped.setdefault(req.pk, (req, []))[1].append(slot)
    return grouped


def earlier_for(row, start, resource_ids):
    return [
        f"#{other} · {reason or 'fits this time now'}"
        for other, reason in earlier_requests(
            row, start, resource_ids, start - timedelta(minutes=row.travel),
            start + timedelta(minutes=row.duration))
    ]


def serialize_request(row, *, slots=None, earlier=None, followup=None, rank=None):
    village = (row.plot or row.farmer).village.name if (row.plot_id or row.farmer_id) else ""
    item = {
        **intake(row),
        "name": row.farmer.name if row.farmer_id else f"Request #{row.pk}",
        "village": village,
        "plot_label": row.plot.label if row.plot_id else None,
        "duration": row.duration,
        "travel": row.travel,
        "tool_type": row.tool_type,
        "arrival": row.created_at,
        "rank": rank,
        "followup": followup,
        "deal": row.deal_id,
        "day": timezone.localdate(row.desired).isoformat() if row.desired else None,
    }
    if slots:
        first = slots[0]
        start = first.start + timedelta(minutes=row.travel or 0)
        item["start"] = start
        item["end"] = first.end
        item["slot_day"] = timezone.localdate(start).isoformat()
        item["codes"] = {s.resource.kind: s.resource_id for s in slots}
        item["resources"] = [s.resource.code for s in slots]
        item["earlier"] = earlier or []
    return item


def dashboard_context(day):
    today = timezone.localdate()
    is_past = day < today
    monday = day - timedelta(days=day.weekday())
    counts = queue().filter(
        desired__gte=midnight(max(monday, today)), desired__lt=midnight(monday + timedelta(days=7))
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

    day_slots = slots_for_requests(day=day)
    assignments = {}
    dispatched = []
    earlier_cache = {}
    for pk, (row, req_slots) in day_slots.items():
        first = req_slots[0]
        start = first.start + timedelta(minutes=row.travel)
        codes = {s.resource.kind: s.resource_id for s in req_slots}
        if row.state == "reserved":
            earlier = earlier_for(row, start, list(codes.values()))
            earlier_cache[pk] = earlier
            assignments[pk] = {
                **intake(row), "name": row.farmer.name, "duration": row.duration,
                "travel": row.travel, "tool_type": row.tool_type, "codes": codes,
                "start": start, "earlier": earlier,
            }
        dispatched.append(serialize_request(
            row, slots=req_slots, earlier=earlier_cache.get(pk),
            followup=attention.get(pk), rank=ranks.get(pk),
        ))

    farmer_ids = {row.farmer_id for row, _ in day_slots.values() if row.farmer_id}
    if not is_past:
        farmer_ids |= {row.farmer_id for row in names if row.farmer_id}

    farmer_requests = {}
    if is_past:
        for item in dispatched:
            if item["farmer"] is not None:
                farmer_requests.setdefault(str(item["farmer"]), []).append(item)
    elif farmer_ids:
        all_reqs = list(
            Request.objects.filter(
                farmer_id__in=farmer_ids,
                state__in=("queued", "reserved", "running", "out", "done", "held"),
            ).select_related("farmer__village", "plot__village").order_by("created_at", "pk")
        )
        missing_slot_ids = [
            r.pk for r in all_reqs
            if r.state in ("reserved", "running", "out", "done") and r.pk not in day_slots
        ]
        extra_slots = slots_for_requests(request_ids=missing_slot_ids) if missing_slot_ids else {}
        for row in all_reqs:
            req_slots = (day_slots.get(row.pk) or extra_slots.get(row.pk) or (None, None))[1]
            earlier = earlier_cache.get(row.pk)
            if earlier is None and row.state == "reserved" and req_slots:
                start = req_slots[0].start + timedelta(minutes=row.travel)
                earlier = earlier_for(row, start, [s.resource_id for s in req_slots])
            farmer_requests.setdefault(str(row.farmer_id), []).append(serialize_request(
                row, slots=req_slots, earlier=earlier,
                followup=attention.get(row.pk), rank=ranks.get(row.pk),
            ))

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
        "dispatched": dispatched,
        "farmer_requests": farmer_requests,
        "is_past": is_past,
        "services": [t for t in equipment_types() if t["active"] and t["bookable"]],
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
        if state == "active":
            rows = rows.exclude(state__in=("done", "cancelled"))
        else:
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


def owner_summary(day):
    """Owner-only operational, fleet, and financial overview."""
    from field.models import Job, Loan, Machine
    from ledger.models import Charge, Receipt, Wage

    zero = Decimal("0.00")
    today = timezone.localdate()
    monday = day - timedelta(days=day.weekday())
    week_days = [monday + timedelta(days=i) for i in range(7)]

    queued_counts = dict(
        queue().filter(
            desired__gte=midnight(max(monday, today)),
            desired__lt=midnight(monday + timedelta(days=7)),
        ).annotate(day=TruncDate("desired")).values("day").annotate(total=Count("pk")).values_list("day", "total")
    )

    week_series = []
    for d in week_days:
        day_slots = slots_for_requests(day=d)
        dispatched_count = sum(1 for row, _ in day_slots.values() if row.state in ("reserved", "running", "out"))
        done_count = sum(1 for row, _ in day_slots.values() if row.state == "done")
        week_series.append({
            "day": d.isoformat(),
            "queued": queued_counts.get(d, 0),
            "dispatched": dispatched_count,
            "done": done_count,
        })

    selected_stats = next((item for item in week_series if item["day"] == day.isoformat()),
                          {"day": day.isoformat(), "queued": 0, "dispatched": 0, "done": 0})

    village_counts = {}
    for row in Request.objects.filter(
        state__in=("queued", "reserved", "running", "out", "done"),
        desired__gte=midnight(monday),
        desired__lt=midnight(monday + timedelta(days=7)),
    ).values("plot__village__name", "farmer__village__name").annotate(total=Count("pk")):
        vname = row["plot__village__name"] or row["farmer__village__name"]
        if vname:
            village_counts[vname] = village_counts.get(vname, 0) + row["total"]
    top_villages = [
        {"name": name, "count": count}
        for name, count in sorted(village_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:5]
    ]

    billed_today = Charge.objects.filter(
        created_at__gte=midnight(today), created_at__lt=midnight(today + timedelta(days=1))
    ).aggregate(total=Sum("amount"))["total"] or zero
    collected_today = Receipt.objects.filter(
        created_at__gte=midnight(today), created_at__lt=midnight(today + timedelta(days=1))
    ).aggregate(total=Sum("amount"))["total"] or zero
    billed_7d = Charge.objects.filter(
        created_at__gte=midnight(today - timedelta(days=6))
    ).aggregate(total=Sum("amount"))["total"] or zero
    collected_7d = Receipt.objects.filter(
        created_at__gte=midnight(today - timedelta(days=6))
    ).aggregate(total=Sum("amount"))["total"] or zero

    total_billed = Charge.objects.aggregate(total=Sum("amount"))["total"] or zero
    total_paid = Receipt.objects.aggregate(total=Sum("amount"))["total"] or zero
    total_outstanding = max(zero, total_billed - total_paid)

    billed_by_village = dict(
        Charge.objects.values("village__name").annotate(total=Sum("amount")).values_list("village__name", "total")
    )
    paid_by_village = dict(
        Receipt.objects.values("charge__village__name").annotate(total=Sum("amount")).values_list("charge__village__name", "total")
    )
    village_dues = []
    for vname, btotal in billed_by_village.items():
        due = (btotal or zero) - (paid_by_village.get(vname) or zero)
        if due > zero and vname:
            village_dues.append({"name": vname, "due": due})
    village_dues.sort(key=lambda item: (-item["due"], item["name"]))
    village_dues = [{"name": item["name"], "due": f"{item['due']:.2f}"} for item in village_dues[:5]]

    wage_agg = Wage.objects.filter(paid__isnull=True).aggregate(count=Count("pk"), total=Sum("amount"))

    return {
        "day_stats": selected_stats,
        "week_series": week_series,
        "top_villages": top_villages,
        "finances": {
            "billed_today": f"{billed_today:.2f}",
            "collected_today": f"{collected_today:.2f}",
            "billed_7d": f"{billed_7d:.2f}",
            "collected_7d": f"{collected_7d:.2f}",
            "total_outstanding": f"{total_outstanding:.2f}",
            "unpaid_wages_count": wage_agg["count"] or 0,
            "unpaid_wages_total": f"{(wage_agg['total'] or zero):.2f}",
            "village_dues": village_dues,
        },
        "operations": {
            "running_jobs": Job.objects.filter(state="running").count(),
            "machines_down": Machine.objects.filter(down=True).count(),
            "service_due": Machine.objects.filter(due__isnull=False, meter__gte=F("due")).count(),
            "open_custody": EquipmentCustody.objects.filter(returned_at__isnull=True).count(),
            "open_tool_loans": Loan.objects.filter(returned__isnull=True).count(),
            "pending_completions": CompletionConfirmation.objects.filter(status="pending_confirmation").count(),
            "pending_registrations": FarmerRegistration.objects.filter(state__in=("pending", "review")).count(),
            "open_issues": FarmerIssue.objects.filter(resolved__isnull=True).count(),
            "attention_notices": Notice.objects.filter(state__in=("pending", "failed", "uncertain")).count(),
        },
    }
