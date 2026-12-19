import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from shared.errors import Problem
from shared.permissions import require_role

from .services import finish_visit, start_visit


@require_POST
@csrf_protect
def finish(request, id, *, complete, post_work):
    require_role(request.user, "F")
    if request.content_type != "multipart/form-data":
        raise Problem(400, "malformed", "Send multipart form data.")
    return JsonResponse(finish_visit(
        actor_id=request.user.pk, job_id=id, token=request.headers.get("Idempotency-Key"),
        data=request.POST, files=request.FILES, complete=complete, post_work=post_work,
    ))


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
