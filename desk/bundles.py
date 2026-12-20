"""Call under the shared command gate. Intervals include inbound travel."""
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from field.models import Job, Machine
from shared.errors import Problem
from shared.permissions import require_role
from .models import EquipmentCustody, EquipmentType, Resource, Slot

DEFAULT_BUNDLES = {
    "tractor": ("tractor",),
    "rotavator": ("tractor", "rotavator", "operator"),
    "drill": ("tractor", "drill", "operator"),
    "combine": ("combine", "operator"),
    "reaper": ("reaper", "operator"),
    "tool": ("tool",),
}
KINDS = DEFAULT_BUNDLES


def bundle_roles(et):
    roles = []
    if et.requires_tractor and et.behavior in ("rotavator", "drill"):
        roles.append("tractor")
    roles.append(et.behavior)
    if et.requires_operator:
        roles.append("operator")
    return tuple(roles)


def bundle_for(service):
    et = EquipmentType.objects.filter(code=service).first()
    if et is not None:
        return bundle_roles(et)
    return DEFAULT_BUNDLES.get(service)


def bundles_map(extra_services=()):
    types = list(EquipmentType.objects.order_by("position", "code"))
    if not types:
        return dict(DEFAULT_BUNDLES)
    result = {et.code: bundle_roles(et) for et in types if et.active and et.bookable}
    for service in extra_services:
        if service and service not in result:
            roles = bundle_for(service)
            if roles:
                result[service] = roles
    return result


def interval(row, start):
    et = EquipmentType.objects.filter(code=row.service).first()
    behavior = et.behavior if et else row.service
    if (timezone.is_naive(start) or not row.duration or row.duration < 1
            or row.travel is None or (row.travel != 0 if behavior == "tool" else row.travel < 30)):
        raise Problem(422, "invalid_measurement", "Check duration and inbound travel.")
    try:
        left = start - timedelta(minutes=row.travel)
        right = start + timedelta(minutes=row.duration)
        if start < row.desired or right > row.latest or left.year < 2 or right.year > 9998:
            raise ValueError
    except (OverflowError, ValueError):
        raise Problem(422, "invalid_measurement", "Work must fit inside the request window.") from None
    return left, right


def unavailable(ids, *, exclude_request=None):
    """Include overdue work and equipment still dispatched/in-use outside the facility."""
    busy = set(Machine.objects.filter(resource_id__in=ids, down=True)
               .values_list("resource_id", flat=True))
    busy.update(Slot.objects.filter(resource_id__in=ids, released=None,
                                   request__state__in=["running", "out"])
                .values_list("resource_id", flat=True))
    custody = EquipmentCustody.objects.filter(resource_id__in=ids, returned_at=None)
    if exclude_request is not None:
        custody = custody.exclude(request_id=exclude_request)
    busy.update(custody.values_list("resource_id", flat=True))
    visits = Job.objects.filter(state="running").filter(
        Q(machine__resource_id__in=ids) | Q(attachment_id__in=ids)
        | Q(operator__resource__id__in=ids))
    for triple in visits.values_list("machine__resource_id", "attachment_id", "operator__resource__id"):
        busy.update(triple)
    return busy


def overlaps(ids, left, right, exclude):
    return Slot.objects.filter(resource_id__in=ids, released=None, start__lt=right,
                               end__gt=left).exclude(request_id=exclude).exists()


def validate(row, start, ids):
    if row.state not in ("queued", "reserved"):
        raise Problem(409, "already_closed", "Only queued or reserved work can be assigned.")
    if not row.rate:
        raise Problem(422, "invalid_measurement", "Confirm a rate before booking.")
    left, right = interval(row, start)
    units = list(Resource.objects.filter(pk__in=ids).select_related("operator"))
    et = EquipmentType.objects.filter(code=row.service).first()
    kinds = bundle_roles(et) if et else DEFAULT_BUNDLES.get(row.service)
    if not kinds:
        raise Problem(422, "invalid_measurement", "Service unavailable.")
    behavior = et.behavior if et else row.service
    custom_type_mismatch = (
        et is not None and et.code != et.behavior
        and not any(u.kind == et.behavior and u.type_code == et.code for u in units)
    )
    if behavior == "tool":
        expected_count = int(row.requested_quantity or 1)
        valid_bundle = (
            len(ids) == len(set(ids)) == expected_count == len(units)
            and all(u.kind == "tool" and (not row.tool_type or u.code.startswith(row.tool_type)) for u in units)
        )
    else:
        valid_bundle = (
            len(ids) == len(units) == len(kinds)
            and {u.kind for u in units} == set(kinds)
            and not custom_type_mismatch
        )
    if not valid_bundle:
        raise Problem(422, "invalid_measurement", "Choose the exact resource bundle.")
    for unit in units:
        if unit.operator_id:
            try:
                require_role(unit.operator, "F")
            except Problem:
                raise Problem(409, "slot_taken", "Choose an active field operator.") from None
    inactive_types = EquipmentType.objects.filter(
        code__in=[u.type_code for u in units if u.type_code], active=False)
    if (any(not u.active for u in units) or inactive_types.exists()
            or unavailable(ids, exclude_request=row.pk) or overlaps(ids, left, right, row.pk)):
        raise Problem(409, "slot_taken", "Refresh availability.",
                      {"resources": "A selected unit is busy, inactive or on leave."})
    return left, right
