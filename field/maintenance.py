from decimal import Decimal

from django import forms
from django.db.models import Sum
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from desk.bundles import unavailable
from shared.commands import execute
from shared.errors import Problem
from shared.permissions import require_role

from .forms import FieldForm, reading
from .models import Machine, Movement, Part, Service
from .views import json_body


class ServiceForm(FieldForm):
    error_message = "Check the service details."
    reading = reading()
    cost = forms.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal(0))


def service_machine(*, actor_id, machine_id, token, payload):
    if not isinstance(payload, dict) or set(payload) != {"reading", "cost"}:
        raise Problem(400, "malformed", "Supply reading and cost.")
    values = ServiceForm(payload).validated()

    def apply(actor, machine):
        if unavailable([machine.resource_id]):
            raise Problem(409, "slot_taken", "Service requires an idle machine.")
        if values["reading"] != machine.meter or not machine.interval:
            raise Problem(422, "invalid_measurement", "Use the current meter and configure an interval.")
        due = machine.meter + machine.interval
        if due >= Decimal("10000000000"):
            raise Problem(422, "invalid_measurement", "The next due meter exceeds the supported range.")
        record = Service.objects.create(machine=machine, mechanic=actor, **values)
        now = timezone.now()
        machine.due = due
        machine.last_service_meter = machine.meter
        machine.last_service_at = now
        machine.save(update_fields=["due", "last_service_meter", "last_service_at"])
        from .fleet_services import sync_alerts
        sync_alerts(machine)
        return record.pk, "serviced"

    return execute(actor_id=actor_id, roles="MO", token=token, action="service",
                   subject=f"machine:{machine_id}", payload=payload,
                   scope=lambda _: Machine.objects.filter(pk=machine_id).first(), apply=apply)


def move_part(*, actor_id, part_id, token, payload):
    if (not isinstance(payload, dict) or not {"delta", "reason"} <= payload.keys()
            or payload.keys() - {"delta", "reason", "service"}):
        raise Problem(400, "malformed", "Supply units and a reason.")
    delta, reason, service_id = payload["delta"], payload["reason"], payload.get("service")
    if (type(delta) is not int or not -(2**31) <= delta < 2**31 or not delta
            or not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 255 or "\x00" in reason
            or ("service" in payload and (type(service_id) is not int or not 0 < service_id < 2**63))):
        raise Problem(400, "malformed", "Check units, reason and service reference.")
    try:
        reason.encode()
    except UnicodeError:
        raise Problem(400, "malformed", "Invalid reason.") from None

    def apply(actor, part):
        if service_id is not None:
            if delta > 0:
                raise Problem(422, "invalid_movement", "Only issues can be linked to a service.")
            if not Service.objects.filter(pk=service_id).exists():
                raise Problem(404, "not_found", "Service unavailable.")
        balance = Movement.objects.filter(part=part).aggregate(total=Sum("delta", default=0))["total"]
        if balance + delta < 0:
            raise Problem(409, "insufficient_stock", "There are not enough units on hand.")
        movement_kind = "issue" if delta < 0 and service_id is not None else "receipt" if delta > 0 else "adjustment"
        movement = Movement.objects.create(
            part=part, delta=delta, kind=movement_kind, unit_cost=part.unit_cost,
            reason=reason.strip(), service_id=service_id, recorded_by=actor,
        )
        return movement.pk, "recorded"

    return execute(actor_id=actor_id, roles="MO", token=token, action="part_move",
                   subject=f"part:{part_id}", payload=payload,
                   scope=lambda _: Part.objects.filter(pk=part_id).first(), apply=apply)


@require_POST
@csrf_protect
def service_view(request, id):
    require_role(request.user, "MO")
    return JsonResponse(service_machine(actor_id=request.user.pk, machine_id=id,
                                        token=request.headers.get("Idempotency-Key"),
                                        payload=json_body(request)))


@require_POST
@csrf_protect
def move_view(request, id):
    require_role(request.user, "MO")
    return JsonResponse(move_part(actor_id=request.user.pk, part_id=id,
                                  token=request.headers.get("Idempotency-Key"),
                                  payload=json_body(request)))
