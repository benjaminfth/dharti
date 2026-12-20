"""HTTP views for two-step work completion and WhatsApp notification retries."""
import json
from uuid import uuid4

from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from shared.errors import Problem
from shared.permissions import require_role
from . import completions


def _json_body(request):
    if not request.body:
        return {}
    if request.content_type != "application/json":
        raise Problem(400, "malformed", "Send a JSON object.")
    try:
        data = json.loads(request.body)
    except (ValueError, RecursionError) as exc:
        raise Problem(400, "malformed", "Send a JSON object.") from exc
    if not isinstance(data, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    return data


@require_POST
@csrf_protect
def submit(request, id):
    require_role(request.user, "F")
    if request.content_type != "multipart/form-data":
        raise Problem(400, "malformed", "Send multipart form data.")
    return JsonResponse(completions.submit_completion(
        actor_id=request.user.pk,
        job_id=id,
        token=request.headers.get("Idempotency-Key"),
        data=request.POST,
        files=request.FILES,
    ))


@require_GET
def dashboard(request):
    require_role(request.user, "DO")
    status_filter = request.GET.get("status", "").strip()
    if status_filter not in ("", "pending_confirmation", "confirmed"):
        status_filter = ""
    query = request.GET.get("q", "")[:255]
    context = completions.list_completions(status_filter=status_filter, query=query)
    return render(request, "completions.html", {
        "title": "Confirmations",
        **context,
        "csrf_token_value": str(uuid4()),
    })


@require_POST
@csrf_protect
def confirm(request, id):
    require_role(request.user, {"Farmer", "D", "O"})
    payload = _json_body(request)
    version = payload.get("version")
    if version is not None and (type(version) is not int or version < 1):
        raise Problem(400, "malformed", "Provide a valid version.")
    return JsonResponse(completions.confirm_completion(
        actor=request.user,
        confirmation_id=id,
        token=request.headers.get("Idempotency-Key"),
        version=version,
    ))


@require_POST
@csrf_protect
def retry_notice(request, id):
    require_role(request.user, "DO")
    return JsonResponse(completions.retry_completion_notice(
        actor_id=request.user.pk,
        confirmation_id=id,
    ))


@require_GET
def proof(request, id):
    data = completions.proof_for_actor(request.user, id)
    if not data:
        raise Http404("Completion image not found.")
    return HttpResponse(data, content_type="image/jpeg")
