from datetime import timedelta
import os

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.db import DatabaseError
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from desk.models import Farmer, FarmerRegistration, Gate
from desk.views import filters, read_day
from field.queries import work_context
from .errors import Problem
from .permissions import LANDINGS, require_role

QUICK_ROLES = (("owner", "Owner"), ("dispatcher", "Dispatcher"), ("field_operator", "Field operator"), ("farmer", "Farmer"))


def quick_login_enabled():
    return os.getenv("DHARTI_QUICK_LOGIN", "false").lower() == "true"


@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def sign_in(request):
    if request.method == "GET":
        return render(request, "login.html", {"quick_login": quick_login_enabled(), "quick_roles": QUICK_ROLES,
                                               "password_changed": request.GET.get("password_changed") == "1"})
    fields = request.POST
    quick_roles = {"owner": "demo_owner", "dispatcher": "demo_dispatcher", "field_operator": "demo_operator", "farmer": "demo_farmer"}
    if quick_login_enabled() and set(fields) == {"quick_role", "csrfmiddlewaretoken"}:
        username = quick_roles.get(fields.get("quick_role"))
        password = os.getenv(f"DHARTI_QUICK_LOGIN_{fields.get('quick_role', '').upper()}_PASSWORD") if username else None
        actor = authenticate(request, username=username, password=password) if password else None
        if actor is None:
            return render(request, "login.html", {"failed": True, "quick_login": True, "quick_roles": QUICK_ROLES})
        role = require_role(actor, LANDINGS)
        if role == "Farmer" and not Farmer.objects.filter(user=actor).exists():
            return render(request, "login.html", {"failed": True, "quick_login": True, "quick_roles": QUICK_ROLES})
        login(request, actor)
        request.session.set_expiry(timezone.now() + timedelta(hours=2))
        return redirect(LANDINGS[role])
    if (request.content_type != "application/x-www-form-urlencoded"
            or set(fields) - {"username", "password", "csrfmiddlewaretoken"}
            or any(len(fields.getlist(k)) != 1 or not 1 <= len(fields[k]) <= 255
                   for k in ("username", "password"))):
        raise Problem(400, "malformed", "Enter your username and password.")
    username = fields["username"].strip()
    password = fields["password"]
    actor = authenticate(request, username=username, password=password)
    if actor is None:
        message = "Sign-in failed. Check your username and password."
        inactive = get_user_model().objects.filter(username=username, is_active=False,
                                                   groups__name="Farmer").first()
        verified = check_password(password, inactive.password if inactive else "!")
        if verified and inactive:
            if FarmerRegistration.objects.filter(user=inactive, state__in=["pending", "review"]).exists():
                message = "Your registration is awaiting office approval."
            else:
                message = "Your portal access is inactive. Contact the rental office."
        return render(request, "login.html", {"failed": True, "feedback": message})
    role = require_role(actor, LANDINGS)
    if role == "Farmer" and not Farmer.objects.filter(user=actor).exists():
        return render(request, "login.html", {"failed": True, "feedback":
                      "Your farmer profile needs to be linked. Contact the rental office."})
    login(request, actor)
    request.session.set_expiry(timezone.now() + timedelta(hours=2))
    return redirect(LANDINGS[role])


@require_POST
def sign_out(request):
    if not request.user.is_authenticated:
        raise Problem(401, "login_required", "Please sign in.")
    logout(request)
    return redirect("/login/")


@require_GET
def work_data(request):
    require_role(request.user, "FDO")
    params = filters(request, {"day", "page", "sort"})
    page = params.get("page", "1")
    if not page.isascii() or not page.isdigit() or not 1 <= int(page) <= 2147483647:
        raise Problem(400, "malformed", "Check the page number.")
    day = read_day(params["day"]) if "day" in params else timezone.localdate()
    work = work_context(request.user, day, int(page), params.get("sort", "id"))
    from desk.models import Request
    rows = Request.objects.select_related("farmer", "plot").in_bulk(
        item["request"] for item in work["items"])
    for item in work["items"]:
        row = rows[item["request"]]
        item.update(farmer=row.farmer.name, plot=row.plot.label, service=row.service,
                    acres=str(row.plot.acres), crop=row.crop)
    return JsonResponse({key: work[key] for key in ("items", "page", "has_more")})


def current_visit(actor, active):
    if active:
        from field.queries import assigned_jobs
        return assigned_jobs(actor).defer("photo").select_related(
            "request__farmer", "request__plot__village", "machine__resource").filter(
                pk=active["job"], operator=actor, state="running").first()


@require_GET
def landing(request, roles, title):
    operator_page = request.resolver_match.url_name in {"work", "collections"}
    try:
        role = require_role(request.user, roles)
    except Problem as error:
        if operator_page and "text/html" in request.headers.get("Accept", ""):
            return render(request, "mobile/access.html", {"denied": error.status == 403},
                          status=error.status)
        raise
    if operator_page and role == "F":
        active = None
        visit = None
        if request.resolver_match.url_name == "work":
            active = work_context(request.user, timezone.localdate())["active"]
            visit = current_visit(request.user, active)
            if active and visit:
                active = {
                    **active,
                    "machine_id": visit.machine_id,
                    "code": visit.machine.resource.code,
                    "village": visit.request.plot.village.name if visit.request.plot_id else "",
                    "farmer": visit.request.farmer.name if visit.request.farmer_id else "",
                    "service": visit.request.service,
                    "plot": visit.request.plot.label if visit.request.plot_id else "",
                    "acres": str(visit.request.plot.acres) if visit.request.plot_id else "",
                }
        return render(request, "mobile/shell.html", {
            "active_job": active, "visit": visit,
            "title": title, "remaining": request.session.get_expiry_age(),
        })
    return render(request, "landing.html", {
        "title": title, "can_message": request.resolver_match.url_name in {"board", "owner"},
    })


@require_GET
def health(request):
    try:
        ready = Gate.objects.filter(pk=1).exists()
    except DatabaseError:
        ready = False
    return JsonResponse({"ok": ready}, status=200 if ready else 503)
