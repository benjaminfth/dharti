"""Settle an accrued gross wage once under the shared command gate."""
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from django.utils import timezone

from field.views import json_body
from shared.commands import execute
from shared.errors import Problem
from shared.permissions import require_role

from .models import Wage


def settle(*, actor_id, wage_id, token, payload):
    if payload != {}:
        raise Problem(400, "malformed", "Wage settlement has no body.")

    def apply(actor, wage):
        if wage.paid is not None:
            raise Problem(409, "already_closed", "This wage was already settled.")
        wage.paid = timezone.now()
        wage.save(update_fields=["paid"])
        return wage.pk, "paid"

    return execute(actor_id=actor_id, roles="O", token=token, action="wage_pay",
                   subject=f"wage:{wage_id}", payload=payload,
                   scope=lambda actor: Wage.objects.filter(pk=wage_id).first(), apply=apply)


@require_POST
@csrf_protect
def pay(request, id):
    require_role(request.user, "O")
    return JsonResponse(settle(actor_id=request.user.pk, wage_id=id,
                               token=request.headers.get("Idempotency-Key"),
                               payload=json_body(request)))
