from datetime import datetime, time, timedelta

from django.db import connection
from django.db.models import Q
from django.utils import timezone

from field.models import Job, Machine
from ledger.models import Charge, Credit
from shared.commands import check_version, lock_gate
from shared.errors import Problem
from .bundles import validate, interval, overlaps
from .commands import timestamp
from .models import EquipmentCustody, Notice, Slot, Request
from .notices import enqueue, key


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
    replacing = moving or is_disrupted(row)
    if not moving and replacing and start < timezone.now():
        raise Problem(422, "invalid_measurement", "Choose a future restart within the agreed window.")
    if moving:
        Slot.objects.filter(request=row, released=None).update(released=timezone.now())
    Slot.objects.bulk_create([
        Slot(request=row, resource_id=pk, start=left, end=right, reason="booking")
        for pk in ids
    ])
    for slot in Slot.objects.filter(request=row, released=None,
                                    resource__kind__in=["tractor", "combine", "reaper"]):
        Machine.objects.get_or_create(resource_id=slot.resource_id)
    result = transition(row, "reserved")
    enqueue(row, "change" if replacing else "confirmation", start)
    return result


def cancel(row, data):
    check_version(row, data["version"])
    if row.state not in ("lead", "queued", "held", "reserved"):
        raise Problem(409, "already_closed", "Work cannot be cancelled.")
    slots = Slot.objects.filter(request=row, released=None)
    old = slots.first() if row.state == "reserved" else None
    if is_disrupted(row) or row.state == "held":
        old = Slot.objects.filter(request=row, released__isnull=False).order_by("-released").first()
    slots.update(released=timezone.now())
    row.note = (row.note + "\nCancelled: " + data["reason"]).strip()
    row.save(update_fields=["note"])
    result = transition(row, "cancelled")
    if old:
        enqueue(row, "cancel", old.start + timedelta(minutes=row.travel))
    elif row.farmer_id:
        Notice.objects.get_or_create(key=key(row, "cancel"), defaults={
            "request": row, "recipient": row.farmer.phone, "kind": "cancel",
            "body": f"Request #{row.pk} ({row.service or 'farm work'}) was rejected.",
        })
    return result


def farmer_cancellation_blocker(row):
    """Return a user-safe reason when a farmer cannot cancel this request."""
    if row.state not in ("lead", "queued", "held"):
        return "This booking can no longer be cancelled online. Contact Dharti staff for assistance."
    if Slot.objects.filter(request=row, released__isnull=True).exists():
        return "This booking has an active assignment. Contact Dharti staff for assistance."
    if Job.objects.filter(request=row).exists():
        return "Work has started or has a recorded job. Contact Dharti staff for assistance."
    if (Charge.objects.filter(Q(request=row) | Q(job__request=row)).exists()
            or Credit.objects.filter(request=row).exists()):
        return "This booking has a financial record and needs staff review."
    return None


def cancel_farmer(row, actor, version, reason):
    """Transition only an unassigned, unsettled booking owned by its farmer."""
    check_version(row, version)
    blocker = farmer_cancellation_blocker(row)
    if blocker:
        raise Problem(409, "cancellation_unavailable", blocker)
    now = timezone.now()
    row.state = "cancelled"
    row.version += 1
    row.cancelled_at = now
    row.cancelled_by = actor
    row.cancellation_source = "farmer"
    row.cancellation_reason = reason
    row.save(update_fields=["state", "version", "cancelled_at", "cancelled_by",
                            "cancellation_source", "cancellation_reason"])
    return row.pk, "cancelled"


def hold(row, data):
    check_version(row, data["version"])
    if data["hold"]:
        if row.state not in ("queued", "reserved") or row.rate is None:
            raise Problem(409, "already_closed", "Only priced queued or reserved work can be held.")
        slots = Slot.objects.filter(request=row, released=None, reason="booking")
        old = slots.order_by("pk").first() if row.state == "reserved" else None
        slots.update(released=timezone.now())
        if old is None:
            Notice.objects.filter(request=row, state__in=["pending", "failed"]).update(state="suppressed")
        state = "held"
    else:
        if row.state != "held":
            raise Problem(409, "already_closed", "Only held work can return to the queue.")
        Notice.objects.filter(request=row, state__in=["pending", "failed"]).update(state="suppressed")
        old = None
        state = "queued"
    row.note = (row.note + "\n" + ("Held: " if data["hold"] else "Released: ") + data["reason"]).strip()
    row.save(update_fields=["note"])
    result = transition(row, state)
    if old:
        enqueue(row, "change", old.start + timedelta(minutes=row.travel))
    return result


def begin(row, actor):
    if row.state != "reserved" or not Slot.objects.filter(
            request=row, released=None, resource__operator=actor).exists():
        raise Problem(404, "not_found", "Assignment unavailable.")
    transition(row, "running")
    EquipmentCustody.objects.filter(
        request=row, returned_at=None, status="dispatched",
    ).update(status="in_use")


def is_disrupted(row):
    return row.state == "queued" and Notice.objects.filter(key=key(row, "change")).exists()


def require_command():
    if not connection.in_atomic_block:
        raise RuntimeError("Recovery must run inside the caller's gated command.")
    lock_gate()


def disrupt(resource):
    """B's fault command closes interrupted visits first. Return affected request IDs."""
    require_command()
    now = timezone.now()
    slots = Slot.objects.filter(resource=resource, released=None, reason="booking").filter(
        Q(request__state="running") | Q(request__state="reserved", end__gt=now))
    rows = Request.objects.filter(pk__in=slots.values("request_id")).select_related("farmer")
    affected = []
    for row in rows.order_by("created_at", "pk"):
        if row.state == "running":
            latest = Job.objects.filter(request=row).order_by("-start", "-pk").values_list(
                "state", flat=True).first()
            if latest != "interrupted":
                raise Problem(409, "slot_taken", "Close the interrupted visit before releasing work.")
        bundle = Slot.objects.filter(request=row, released=None, reason="booking")
        start = bundle.get(resource=resource).start + timedelta(minutes=row.travel)
        bundle.update(released=now)
        transition(row, "queued")
        enqueue(row, "change", start)
        affected.append(row.pk)
    return affected


def enqueue_reaper(parent):
    """The parent one-to-one constraint also protects retries after pricing."""
    require_command()
    parent = Request.objects.get(pk=parent.pk)
    if parent.service != "combine" or parent.state != "done":
        raise Problem(409, "already_closed", "Reaping follows a completed combine job.")
    existing = Request.objects.filter(
        Q(parent=parent) | Q(prerequisite=parent, service="reaper")
    ).exclude(state="cancelled").first()
    if existing:
        return existing.pk
    if parent.order_id and parent.plot_id:
        order_reaper = Request.objects.filter(
            order_id=parent.order_id, plot_id=parent.plot_id, service="reaper"
        ).exclude(state="cancelled").first()
        if order_reaper:
            return order_reaper.pk
    tomorrow = timezone.localdate() + timedelta(days=1)
    start = timezone.make_aware(datetime.combine(tomorrow, time(6)))
    child, _ = Request.objects.get_or_create(parent=parent, defaults={
        "farmer_id": parent.farmer_id, "phone": parent.phone, "plot_id": parent.plot_id,
        "crop": parent.crop, "channel": parent.channel, "service": "reaper",
        "state": "queued", "desired": start, "latest": start + timedelta(days=7),
        "duration": 120, "travel": 30,
    })
    return child.pk


def complete(row):
    require_command()
    if row.state not in ("running", "pending_confirmation"):
        raise Problem(409, "already_closed", "Work is not running.")
    Slot.objects.filter(request=row, released=None).update(released=timezone.now())
    transition(row, "done")
    if row.service == "combine":
        enqueue_reaper(row)
