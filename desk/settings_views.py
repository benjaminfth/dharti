from django.http import JsonResponse
from django.urls import path
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_GET, require_POST

from shared.commands import execute
from shared.permissions import require_role
from .commands import integer, invalid, read_object
from .employees import create_employee, delete_employee, employees, edit_employee, reset_password
from .passwords import password_page
from .roster import book_leave, release_leave, roster
from .catalog import (activate_unit, create_equipment_type, equipment, equipment_types, register_unit,
                      save_village, terms, update_business, update_equipment_type, villages)
from .models import Event
from .views import dashboard, filters


@require_GET
def settings_page(request):
    return dashboard(request)


@require_GET
def settings_data(request):
    role = require_role(request.user, "DO")
    page = filters(request, {"page"}).get("page", "1")
    if not page.isascii() or not page.isdigit() or not integer(int(page)):
        invalid("page")
    result = roster()
    if role == "O":
        offset = (int(page) - 1) * 25
        events = list(Event.objects.select_related("actor").order_by("-pk")[offset:offset + 26])
        result["more"] = len(events) > 25
        result["audit"] = [
            {"id": e.pk, "actor": e.actor.username, "time": e.created_at, "action": e.action,
             "subject": e.subject if ":" in e.subject else f"Record #{e.result.get('id', e.pk)}",
             "status": e.result.get("status", "recorded")} for e in events[:25]
        ]
        result["resources"] = equipment()
        result["equipment_types"] = equipment_types()
        result["villages"] = villages()
        result["business"] = terms()
        result["employees"] = list(employees())
    return JsonResponse(result)


@require_POST
@sensitive_variables()
def save(request, handler, fields, roles, optional=(), id=None):
    require_role(request.user, roles)
    if id is not None and not integer(id):
        invalid("id")
    data = read_object(request, fields, optional)
    for name, value in data.items():
        if name in ("version", "id", "position"):
            if not integer(value):
                invalid(name)
        elif name in ("active", "bookable", "requires_tractor", "requires_operator"):
            if type(value) is not bool:
                invalid(name)
        elif not isinstance(value, str) or len(value) > 255 or "\x00" in value:
            invalid(name)
        elif name != "password":
            data[name] = value.strip()
            if not data[name] and name not in ("phone", "factor", "rate"):
                invalid(name)
    action = handler.__name__
    audit_input = data.copy()
    if "password" in data:
        audit_input["password"] = salted_hmac("employee-command", data["password"],
                                               algorithm="sha256").hexdigest()
    return JsonResponse(execute(
        actor_id=request.user.pk, roles=roles, token=request.headers.get("Idempotency-Key"),
        action=action, subject=f"{action}:{id}" if id else action, payload=audit_input,
        scope=lambda _: True, apply=lambda actor, _: handler(actor, id, data)))


def change(route, handler, fields, roles="O", optional=""):
    return path("settings/" + route, save, {
        "handler": handler, "fields": fields.split(), "optional": optional.split(), "roles": roles,
    })


urlpatterns = [
    path("password/", password_page),
    change("employees/<int:id>/reset/", reset_password, "version password"),
    change("employees/<int:id>/delete/", delete_employee, "version"),
    path("settings/", settings_page),
    path("api/settings/", settings_data),
    change("employees/<int:id>/", edit_employee, "version name phone role active"),
    change("leave/", book_leave, "id start end", "DO"),
    change("leave/<int:id>/release/", release_leave, "version", "DO"),
    change("resources/", register_unit, "code kind"),
    change("resources/<int:id>/", activate_unit, "version active"),
    change("equipment-types/", create_equipment_type, "code name behavior position",
           optional="bookable requires_tractor requires_operator rate"),
    change("equipment-types/<int:id>/", update_equipment_type, "version name position active",
           optional="bookable requires_tractor requires_operator rate"),
    change("villages/", save_village, "district name factor"),
    change("villages/<int:id>/", save_village, "version factor"),
    change("business/", update_business, "version name phone rotavator drill combine tool",
           optional="tractor"),
    change("employees/", create_employee, "username name code phone role password"),
]
