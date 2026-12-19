from django.utils import timezone

from shared.errors import Problem
from .bundles import overlaps, unavailable
from .commands import timestamp
from .models import Resource, Slot


def roster():
    operators = Resource.objects.filter(kind="operator", active=True, operator__is_active=True,
                                        operator__groups__name="F").select_related("operator")
    leave = Slot.objects.filter(reason="leave", released=None, end__gt=timezone.now(),
                                resource__kind="operator").select_related("resource")
    return {
        "operators": [{"id": u.pk, "code": u.code, "name": u.operator.first_name or u.operator.username,
                       "active": u.active} for u in operators.order_by("code")],
        "leave": [{"id": s.pk, "version": 1, "code": s.resource.code, "start": s.start, "end": s.end}
                  for s in leave.order_by("start", "pk")],
    }


def book_leave(actor, pk, data):
    unit = Resource.objects.filter(pk=data["id"], kind="operator", active=True,
                                   operator__is_active=True, operator__groups__name="F").first()
    if not unit:
        raise Problem(404, "not_found", "Operator unavailable.")
    start, end = timestamp(data["start"]), timestamp(data["end"])
    if end <= start or end <= timezone.now():
        raise Problem(422, "invalid_interval", "Leave must end after its start and in the future.")
    if unavailable([unit.pk]) or overlaps([unit.pk], start, end, -1):
        raise Problem(409, "slot_taken", "Operator has assigned work or leave at this time.")
    slot = Slot.objects.create(resource=unit, reason="leave", start=start, end=end)
    return slot.pk, "on_leave"


def release_leave(actor, pk, data):
    slot = Slot.objects.filter(pk=pk, resource__kind="operator", reason="leave").first()
    if not slot:
        raise Problem(404, "not_found", "Leave unavailable.")
    now = timezone.now()
    # A leave slot has exactly one transition from open (1) to released (2).
    if slot.released or slot.end <= now or data["version"] != 1:
        raise Problem(409, "stale_version", "Leave already ended. Refresh the roster.")
    slot.released = now
    slot.save(update_fields=["released"])
    return slot.pk, "released"
