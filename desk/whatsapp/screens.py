import json
import re

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from shared.errors import Problem
from shared.permissions import require_role
from .notices import NOTICE_STATES, services


def filters(request):
    require_role(request.user, "DO")
    params = request.GET
    kind = params.get("kind")
    page = params.get("page", "1")
    sort = params.get("sort", "id")
    if (set(params) - {"kind", "page", "sort"} or any(len(v) != 1 for _, v in params.lists())
            or kind is not None and (not kind.strip() or len(kind) > 255 or kind != kind.strip())
            or not re.fullmatch("[1-9][0-9]{0,9}", page) or int(page) > 2147483647
            or sort not in {"id", "-id"}):
        raise Problem(400, "malformed", "Check message filters.")
    return dict(kind=kind, page=int(page), sort=sort)


@require_GET
def messages(request):
    filters(request)
    manifest = settings.BASE_DIR / "static/shared/dist/manifest.json"
    try:
        entry = json.loads(manifest.read_text(encoding="utf8"))["src/messages.tsx"]
    except (OSError, ValueError, KeyError):
        entry = None
    return render(request, "messages.html", {"entry": entry}, status=200 if entry else 503)


def preview(item):
    row = {key: item[key] for key in ("id", "request", "kind", "state", "body")}
    if (row["state"] not in NOTICE_STATES or any(
            type(row[key]) is not int or not 0 < row[key] < 2**53 for key in ("id", "request"))):
        raise Problem(500, "invalid_notice", "Unable to display this notice.")
    hint = item.get("recipient_hint")
    row["recipient_hint"] = hint if isinstance(hint, str) and re.fullmatch(r"\*{3}[0-9]{2,4}", hint) else "***"
    return row


@require_GET
def read_messages(request):
    query = filters(request)
    result = services().list_notices(request.user, **query)
    return JsonResponse({"items": [preview(row) for row in result["items"]],
                         "page": query["page"], "has_more": bool(result["has_more"])})
