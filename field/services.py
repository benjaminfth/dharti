from datetime import timedelta

from django.db.models import Q
from django.utils.timezone import now

from desk.models import Request, Slot
from shared.commands import check_version, execute
from shared.errors import Problem

from .forms import FinishForm, FuelForm, QuoteForm, StartForm
from .models import Fill, Job, Machine
from .queries import assigned_jobs


def record_fuel(*, actor_id, job_id, token, payload):
    if not isinstance(payload, dict) or set(payload) != {"litres", "cost"}:
        raise Problem(400, "malformed", "Supply litres and cost.")
    values = FuelForm(payload).validated()

    def scope(actor):
        return assigned_jobs(actor).defer("photo").filter(pk=job_id).first()

    def apply(actor, visit):
        if visit.state != "running" or visit.request.state != "running":
            raise Problem(409, "already_closed", "Visit is no longer running.")
        fill = Fill.objects.create(job=visit, machine_id=visit.machine_id, **values)
        return fill.pk, "recorded"

    return execute(
        actor_id=actor_id, roles="F", token=token, action="fuel", subject=f"job:{job_id}",
        payload=payload, scope=scope, apply=apply,
    )


def finish_visit(*, actor_id, job_id, token, data, files, complete, post_work):
    """Validate evidence before the gate and sign, complete and post inside it."""
    form = FinishForm(data, files=files, initial=None)
    evidence = form.validated()
    measurements = {name: data[name] for name in ("final", "idle", "acres")}

    def scope(actor):
        return assigned_jobs(actor).defer("photo").filter(pk=job_id).first()

    def apply(actor, visit):
        if visit.state != "running" or visit.request.state != "running":
            raise Problem(409, "already_closed", "Visit is no longer running.")
        readings = QuoteForm(measurements, initial=visit.initial).validated()
        machine = visit.machine
        if readings["final"] < machine.meter:
            raise Problem(422, "invalid_measurement", "Check the final reading.",
                          {"final": "Reading is below the machine meter."})
        signed_at = now()
        visit.end = visit.assent = signed_at
        visit.final = readings["final"]
        visit.idle = readings["idle"]
        visit.acres = readings["acres"]
        visit.photo = evidence["photo"]
        visit.state = "signed"
        visit.save(update_fields=["end", "assent", "final", "idle", "acres", "photo", "state"])
        previous_meter = machine.meter
        machine.meter = visit.final
        machine.save(update_fields=["meter"])
        from .fleet_services import record_meter_log
        record_meter_log(
            machine=machine, previous=previous_meter, new=visit.final,
            source="job", actor=actor, job=visit, reason=f"Job #{visit.pk} completed",
        )
        complete(visit.request)
        post_work(visit)
        return visit.pk, visit.state

    return execute(
        actor_id=actor_id, roles="F", token=token, action="finish", subject=f"job:{job_id}",
        payload={**measurements, "assent": True, "photo_digest": form.photo_digest},
        scope=scope, apply=apply,
    )


def start_visit(*, actor_id, request_id, token, payload, begin):
    """Start a visit in the shared gate, calling the desk-owned begin transition."""

    if (not isinstance(payload, dict) or set(payload) != {"version", "initial"}
            or type(payload["version"]) is not int or payload["version"] < 1):
        raise Problem(400, "malformed", "Supply a version and initial meter reading.")
    StartForm(payload, meter=0).validated()

    def scope(actor):
        assigned = Slot.objects.filter(
            resource__operator=actor, released__isnull=True, reason="booking",
        ).values("request_id")
        return Request.objects.filter(pk=request_id, pk__in=assigned).first()

    def apply(actor, booking):
        check_version(booking, payload["version"])
        if booking.state != "reserved":
            raise Problem(409, "already_closed", "Booking is no longer reserved.")
        slots = list(Slot.objects.filter(
            request=booking, released__isnull=True, reason="booking",
        ).select_related("resource"))
        machine, attachment_id, operator_slot = visit_resources(booking, slots, actor)
        started_at = now()
        arrival = operator_slot.start + timedelta(minutes=booking.travel)
        if not arrival <= started_at < operator_slot.end:
            raise Problem(409, "slot_taken", "Start within the reserved work window.")

        busy = Q(operator=actor) | Q(machine=machine)
        if attachment_id is not None:
            busy |= Q(attachment_id=attachment_id)
        if Job.objects.filter(busy, state="running").exists():
            raise Problem(409, "slot_taken", "An assigned resource is already working.")
        readings = StartForm(payload, meter=machine.meter).validated()

        begin(booking, actor)
        visit = Job.objects.create(
            request=booking, operator=actor, machine=machine, attachment_id=attachment_id,
            start=started_at, initial=readings["initial"],
        )
        return visit.pk, visit.state

    return execute(
        actor_id=actor_id, roles="F", token=token, action="start",
        subject=f"request:{request_id}", payload=payload, scope=scope, apply=apply,
    )


def visit_resources(booking, slots, actor):
    from desk.bundles import bundle_for
    expected = set(bundle_for(booking.service) or ())
    by_kind = {slot.resource.kind: slot for slot in slots}
    primary = next((kind for kind in ("tractor", "combine", "reaper") if kind in expected), None)
    if (not primary or "operator" not in expected
            or set(by_kind) != expected or len(slots) != len(expected)
            or any(not slot.resource.active for slot in slots)):
        raise Problem(409, "slot_taken", "The assigned bundle is unavailable.")

    operator = by_kind["operator"]
    if any((slot.start, slot.end) != (operator.start, operator.end) for slot in slots):
        raise Problem(409, "slot_taken", "The assigned slots no longer agree.")
    resource_ids = [slot.resource_id for slot in slots]
    machines = Machine.objects.filter(resource_id__in=resource_ids)
    machine = machines.filter(resource_id=by_kind[primary].resource_id).first()
    if operator.resource.operator_id != actor.pk or machine is None or machines.filter(down=True).exists():
        raise Problem(409, "slot_taken", "The assigned bundle is unavailable.")
    attachment = next((kind for kind in ("rotavator", "drill") if kind in expected), None)
    attachment_id = by_kind[attachment].resource_id if attachment else None
    return machine, attachment_id, operator
