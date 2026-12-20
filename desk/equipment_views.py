"""Dispatcher/Owner views for Equipment Tracking and Return Management."""
import json

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from shared.errors import Problem
from shared.permissions import require_role
from . import equipment


def _json_body(request):
    if request.content_type != "application/json":
        raise Problem(400, "malformed", "Send a JSON object.")
    try:
        data = json.loads(request.body)
    except (ValueError, RecursionError) as exc:
        raise Problem(400, "malformed", "Send a JSON object.") from exc
    if not isinstance(data, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    return data


@require_GET
def tracking(request):
    require_role(request.user, "DO")
    status_filter = request.GET.get("status", "").strip()
    if status_filter not in ("", "reserved", "dispatched", "in_use", "overdue", "returned", "available"):
        status_filter = ""
    query = request.GET.get("q", "")[:255]
    context = equipment.tracking_context(status_filter=status_filter, query=query)
    return render(request, "equipment_tracking.html", {
        "title": "Equipment tracking",
        **context,
    })


@require_POST
@csrf_protect
def dispatch(request):
    require_role(request.user, "DO")
    return JsonResponse(equipment.dispatch_equipment(
        actor_id=request.user.pk,
        token=request.headers.get("Idempotency-Key"),
        payload=_json_body(request),
    ))


@require_POST
@csrf_protect
def receive(request, id):
    require_role(request.user, "DO")
    return JsonResponse(equipment.return_equipment(
        actor_id=request.user.pk,
        custody_id=id,
        token=request.headers.get("Idempotency-Key"),
        payload=_json_body(request),
    ))


@require_POST
@csrf_protect
def set_status(request, id):
    require_role(request.user, "DO")
    return JsonResponse(equipment.update_equipment_status(
        actor_id=request.user.pk,
        custody_id=id,
        token=request.headers.get("Idempotency-Key"),
        payload=_json_body(request),
    ))
