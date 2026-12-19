from uuid import uuid4

from django.contrib.auth import logout
from django.contrib.auth.hashers import check_password, make_password
from django.shortcuts import redirect, render
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from shared.commands import execute
from shared.errors import Problem
from shared.permissions import STAFF_LANDINGS as LANDINGS
from .commands import invalid
from .employees import directory, profile, revoke, set_password


def credential(user):
    info = profile(user)
    return info.setup_hash if info.temporary else user.password


@require_http_methods(["GET", "POST"])
@sensitive_post_parameters()
@sensitive_variables()
def password_page(request):
    def form(error=""):
        return render(request, "password.html", {"title": "Staff password", "error": error,
                                                "token": uuid4()})

    if request.method == "GET":
        return form()
    values = request.POST
    if (request.content_type != "application/x-www-form-urlencoded"
            or set(values) != {"username", "current", "password", "confirmation",
                               "token", "csrfmiddlewaretoken"}
            or any(len(values.getlist(k)) != 1 or not 1 <= len(v) <= 255 or "\x00" in v
                   for k, v in values.items())):
        invalid()
    username = values["username"].strip()
    user = directory().filter(username=username, is_active=True).first()
    current = values["current"]
    encoded = credential(user) if user else None
    if not encoded:
        make_password(current)
    if not encoded or not check_password(current, encoded):
        return form("Check your username and current or temporary password.")
    password = values["password"]
    if password == current or password != values["confirmation"]:
        return form("Choose a different password and enter it twice.")
    try:
        set_password(user, password)
    except Problem as exc:
        return form(exc.data["message"])

    def apply(actor, target):
        if credential(target) != encoded:
            raise Problem(409, "stale_version", "Credentials changed. Please sign in again.")
        info = profile(target)
        target.password = user.password
        target.save(update_fields=["password"])
        revoke(info)
        info.temporary = False
        info.setup_hash = ""
        info.version += 1
        info.save()
        return target.pk, "changed"

    execute(actor_id=user.pk, roles=LANDINGS, token=values["token"], action="change_password",
            subject=f"employee:{user.pk}", scope=lambda actor: directory().filter(pk=actor.pk).first(),
            payload={"change": salted_hmac("staff-change", encoded + password,
                                           algorithm="sha256").hexdigest()}, apply=apply)
    logout(request)
    return redirect("/login/")
