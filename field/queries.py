from datetime import timedelta

from django.db.models import Q, DurationField, Exists, ExpressionWrapper, F, OuterRef
from django.utils import timezone

from desk.models import Slot
from shared.errors import Problem
from shared.permissions import require_role

from .models import Job, Loan

PAGE_SIZE = 25


def assigned_jobs(actor):
    """Signed jobs retain their original owner after completion releases slots."""
    slots = Slot.objects.filter(request_id=OuterRef("request_id"), released=None,
                                resource__active=True, reason="booking")
    operator = Exists(slots.filter(resource__operator=actor))
    machine = Exists(slots.filter(resource_id=OuterRef("machine__resource_id")))
    return Job.objects.filter(operator=actor).filter(~Q(state="running") | (operator & machine))


def work_context(actor, day, page=1, sort="id"):
    role = require_role(actor, "FDO")
    if page < 1 or sort not in ("id", "-id"):
        raise Problem(400, "malformed", "Check page and sort.")

    slots = Slot.objects.filter(
        released=None, request__state="reserved", resource__kind__in=["tractor", "combine", "reaper"],
        resource__machine__isnull=False,
    )
    active = None
    if role == "F":
        assignment = Slot.objects.filter(
            request_id=OuterRef("request_id"), resource__operator=actor, released=None,
        )
        slots = slots.filter(Exists(assignment))
        job = assigned_jobs(actor).filter(state="running").values(
            "id", "request_id", "machine__resource__code", "initial",
        ).first()
        if job:
            active = {"job": job["id"], "request": job["request_id"],
                      "machine": job["machine__resource__code"], "initial": str(job["initial"])}

    # Slot.start includes inbound travel, which can fall on the previous day.
    travel = ExpressionWrapper(
        F("request__travel") * timedelta(minutes=1), output_field=DurationField(),
    )
    slots = slots.annotate(work_start=F("start") + travel).filter(work_start__date=day)
    order = "request_id" if sort == "id" else "-request_id"
    offset = (page - 1) * PAGE_SIZE
    rows = list(slots.select_related("request__plot__village", "resource__machine")
                .order_by(order)[offset:offset + PAGE_SIZE + 1])
    items = [
        {
            "request": slot.request_id,
            "version": slot.request.version,
            "machine": slot.resource.machine.pk,
            "code": slot.resource.code,
            "village": slot.request.plot.village.name,
            "start": timezone.localtime(slot.work_start).isoformat(),
            "state": slot.request.state,
            "meter": str(slot.resource.machine.meter),
        }
        for slot in rows[:PAGE_SIZE]
    ]
    return {"day": day.isoformat(), "page": page, "has_more": len(rows) > PAGE_SIZE,
            "items": items, "active": active}


def occupied_tools(resource_ids):
    """Desk can recheck these tags under the gate, even after a slot expires."""
    return set(Loan.objects.filter(
        machine__resource_id__in=resource_ids, returned=None,
    ).values_list("machine__resource_id", flat=True))
