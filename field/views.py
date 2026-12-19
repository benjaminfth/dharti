import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from shared.errors import Problem
from shared.permissions import require_role

from .services import start_visit


@require_POST
@csrf_protect
def start(request, id, *, begin):
    require_role(request.user, "F")
    if request.content_type != "application/json":
        raise Problem(400, "malformed", "Send a JSON object.")
    try:
        payload = json.loads(request.body)
    except (ValueError, RecursionError) as exc:
        raise Problem(400, "malformed", "Send a JSON object.") from exc
    return JsonResponse(start_visit(
        actor_id=request.user.pk, request_id=id,
        token=request.headers.get("Idempotency-Key"), payload=payload, begin=begin,
    ))
