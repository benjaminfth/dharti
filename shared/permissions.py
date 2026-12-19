from django.contrib.auth import get_user_model

from .errors import Problem

STAFF_LANDINGS = {"D": "/board/", "O": "/owner/", "F": "/work/", "M": "/fleet/"}
LANDINGS = {**STAFF_LANDINGS, "Farmer": "/farmer/"}


def require_role(actor, allowed):
    if not actor.is_authenticated or not actor.is_active:
        raise Problem(401, "login_required", "Please sign in.")
    roles = list(actor.groups.filter(name__in=LANDINGS).values_list("name", flat=True))
    permitted = allowed if not isinstance(allowed, str) else (
        {"Farmer"} if allowed == "Farmer" else set(allowed))
    if len(roles) != 1 or roles[0] not in permitted:
        raise Problem(403, "forbidden", "Access denied.")
    return roles[0]


def active_actor(actor_id):
    actor = get_user_model().objects.filter(pk=actor_id, is_active=True).first()
    if actor is None:
        raise Problem(401, "login_required", "Please sign in.")
    return actor
