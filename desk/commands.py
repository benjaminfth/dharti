"""Strict JSON input for same-origin desk commands."""
import json
import re
from datetime import datetime

from django.http import JsonResponse
from django.views.decorators.http import require_POST

from shared.commands import execute
from shared.errors import Problem
from shared.permissions import require_role
from .models import Request


def invalid(field="input"):
    raise Problem(400, "malformed", "Check the submitted fields.", {field: "Invalid value."})


def object_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        invalid()
    return obj


def integer(value, minimum=1):
    return type(value) is int and minimum <= value <= 2147483647


def timestamp(value):
    if isinstance(value, str) and re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])", value):
        try:
            result = datetime.fromisoformat(value)
            if 2 <= result.year <= 9998:
                return result
        except ValueError:
            pass
    invalid("time")


def read_object(request, required, optional=()):
    if request.content_type != "application/json":
        invalid()
    try:
        data = json.loads(request.body, object_pairs_hook=object_fields,
                          parse_constant=lambda _: invalid(), parse_float=lambda _: invalid())
    except (ValueError, RecursionError):
        invalid()
    if (not isinstance(data, dict) or not set(required) <= data.keys()
            or data.keys() - set(required) - set(optional)):
        invalid()
    try:
        json.dumps(data, ensure_ascii=False).encode()
    except UnicodeError:
        invalid()
    return data


@require_POST
def command(request, action, handler, required, optional=(), id=None):
    require_role(request.user, "DO")
    if id is not None and not integer(id):
        invalid()
    data = read_object(request, required, optional)
    for name, value in data.items():
        if name == "hold":
            if type(value) is not bool:
                invalid(name)
        elif name == "resources":
            if (not isinstance(value, list) or not 1 <= len(value) <= 3
                    or not all(map(integer, value)) or len(value) != len(set(value))):
                invalid(name)
        elif name in ("version", "farmer", "village", "plot", "duration", "travel", "deal"):
            if not integer(value, 0 if name == "travel" else 1):
                invalid(name)
        elif not isinstance(value, str) or not 1 <= len(value.strip()) <= 255 or "\x00" in value:
            invalid(name)
        else:
            try:
                value.encode()
            except UnicodeError:
                invalid(name)
            data[name] = value.strip()
    result = execute(
        actor_id=request.user.pk, roles="DO", token=request.headers.get("Idempotency-Key"),
        action=action, subject=f"request:{id}" if id else action, payload=data,
        scope=lambda _: Request.objects.filter(pk=id).first() if id else True,
        apply=lambda actor, target: handler(target, data))
    if action in ("reserve", "cancel"):
        from .messaging import notify
        notify(request.user, id, data["version"] + 1)
    return JsonResponse(result)
