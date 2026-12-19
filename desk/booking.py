from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from shared.commands import check_version
from shared.errors import Problem
from .bundles import validate, interval, overlaps
from .commands import timestamp
from .models import Slot, Request
from .notices import enqueue


def transition(row, state):
    row.state = state
    row.version += 1
    row.save(update_fields=["version", "state"])
    return row.pk, state


def earlier_requests(row, start, ids, left, right):
    older = Request.objects.filter(
        Q(created_at__lt=row.created_at) | Q(created_at=row.created_at, pk__lt=row.pk),
        service=row.service, tool_type=row.tool_type, state__in=["queued", "held"],
    ).order_by("created_at", "pk")
    for other in older:
        if other.state == "held":
            yield other.pk, "on hold"
            continue
        if not other.rate:
            yield other.pk, "awaiting rate"
            continue
        if not other.desired <= start < other.latest:
            yield other.pk, "outside requested window"
            continue
        try:
            a, b = interval(other, start)
        except Problem:
            yield other.pk, "duration or travel does not fit"
            continue
        # The candidate interval has already passed exclusion. Only a longer
        # buffer or duration needs another check against neighbouring slots.
        if (a < left or b > right) and overlaps(ids, a, b, row.pk):
            yield other.pk, "longer slot conflicts with another booking or leave"
            continue
        yield other.pk, None


def reserve(row, data):
    check_version(row, data["version"])
    start = timestamp(data["start"])
    ids = data["resources"]
    left, right = validate(row, start, ids)
    for pk, reason in earlier_requests(row, start, ids, left, right):
        if not reason:
            raise Problem(409, "queue_blocked",
                          f"Earlier request #{pk} can use this time and bundle.")
    moving = row.state == "reserved"
    if moving:
        Slot.objects.filter(request=row, released=None).update(released=timezone.now())
    Slot.objects.bulk_create([
        Slot(request=row, resource_id=pk, start=left, end=right, reason="booking")
        for pk in ids
    ])
    result = transition(row, "reserved")
    enqueue(row, "change" if moving else "confirmation", start)
    return result


def cancel(row, data):
    check_version(row, data["version"])
    if row.state not in ("lead", "queued", "held", "reserved"):
        raise Problem(409, "already_closed", "Work cannot be cancelled.")
    slots = Slot.objects.filter(request=row, released=None)
    old = slots.first() if row.state == "reserved" else None
    slots.update(released=timezone.now())
    row.note = (row.note + "\nCancelled: " + data["reason"]).strip()
    row.save(update_fields=["note"])
    result = transition(row, "cancelled")
    if old:
        enqueue(row, "cancel", old.start + timedelta(minutes=row.travel))
    return result


def begin(row, actor):
    if row.state != "reserved" or not Slot.objects.filter(
            request=row, released=None, resource__operator=actor).exists():
        raise Problem(404, "not_found", "Assignment unavailable.")
    transition(row, "running")


def complete(row):
    if row.state != "running":
        raise Problem(409, "already_closed", "Work is not running.")
    Slot.objects.filter(request=row, released=None).update(released=timezone.now())
    transition(row, "done")
