from datetime import date
from functools import lru_cache
import json

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from shared.errors import Problem
from shared.permissions import require_role
from . import queries
from .models import EQUIPMENT_BEHAVIORS, EquipmentType


def invalid():
    raise Problem(400, "malformed", "Check the requested date and filters.")


def filters(request, allowed):
    params = request.GET
    if set(params) - allowed or any(
        len(params.getlist(k)) != 1 or not v.strip() or len(v) > 255 for k, v in params.items()
    ):
        invalid()
    return params


def read_day(value):
    try:
        day = date.fromisoformat(value)
    except (ValueError, TypeError):
        invalid()
    if day.isoformat() != value or not 2 <= day.year <= 9998:
        invalid()
    return day


@require_GET
def schedule(request):
    require_role(request.user, "DO")
    params = filters(request, {"day", "kind", "equipment_type"})
    kind = params.get("kind")
    equipment_type = params.get("equipment_type")
    if kind and kind not in ("operator", *EQUIPMENT_BEHAVIORS):
        invalid()
    if equipment_type and not EquipmentType.objects.filter(code=equipment_type).exists():
        invalid()
    return JsonResponse(queries.board(read_day(params.get("day")), kind, equipment_type))


@require_GET
def inbox(request):
    require_role(request.user, "DO")
    params = filters(request, {"q", "state", "village", "page", "sort"})
    for key in ("page", "village"):
        value = params.get(key, "1")
        if not value.isascii() or not value.isdigit() or not 1 <= int(value) <= 2147483647:
            invalid()
    sort = params.get("sort", "id")
    if sort not in ("id", "-id"):
        invalid()
    return JsonResponse(queries.inbox(params, int(params.get("page", 1)), sort))


@lru_cache(maxsize=1)
def frontend_assets():
    manifest = settings.BASE_DIR / "static/shared/dist/manifest.json"
    return json.loads(manifest.read_text(encoding="utf-8"))["src/main.tsx"]


@require_GET
def staff_order(request, id):
    require_role(request.user, "DO")
    if not 0 < id < 2**63:
        raise Problem(404, "not_found", "Order unavailable.")
    data = queries.staff_order_detail(id)
    if not data:
        raise Problem(404, "not_found", "Order unavailable.")
    return JsonResponse(data)


@require_GET
def dashboard(request, owner=False):
    role = require_role(request.user, "O" if owner else "DO")
    today = timezone.localdate()
    day = read_day(request.GET["day"]) if "day" in request.GET else queries.default_day(today)
    context = {
        **queries.dashboard_context(day), "today": today, "role": role,
        "username": request.user.username, "owner": owner,
        "expires": request.session.get_expiry_date(),
    }
    if owner:
        context["owner_summary"] = queries.owner_summary(day)
    return render(request, "dashboard.html", {
        "title": "Owner overview" if owner else "Dispatch board",
        "dashboard": context, "assets": frontend_assets(),
    })
