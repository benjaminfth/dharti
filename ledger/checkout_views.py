from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from field.views import json_body
from shared.permissions import require_role
from . import checkout_flows


@require_POST
@csrf_protect
def order(request, id):
    require_role(request.user, "DO")
    return JsonResponse(checkout_flows.order(actor_id=request.user.pk, charge_id=id,
                                             token=request.headers.get("Idempotency-Key"),
                                             payload=json_body(request)))


@require_POST
@csrf_protect
def verify(request, id):
    require_role(request.user, "DO")
    return JsonResponse(checkout_flows.verify(actor_id=request.user.pk, attempt_id=id,
                                              token=request.headers.get("Idempotency-Key"),
                                              payload=json_body(request)))
