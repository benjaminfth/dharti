"""Integration adapters for B's scoped Work query and transactional commands."""
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from desk.views import filters, invalid, read_day
from field.forms import QuoteForm
from field.models import Job
from field.queries import work_context
from .errors import Problem
from .permissions import require_role


def work_data(request, allowed):
    require_role(request.user, "FDO")
    params = filters(request, allowed)
    page = params.get("page", "1")
    if not page.isascii() or not page.isdigit() or not 1 <= int(page) <= 2147483647:
        invalid()
    day = read_day(params["day"]) if "day" in params else timezone.localdate()
    return work_context(request.user, day, int(page), params.get("sort", "id"))


@require_GET
def work(request):
    return JsonResponse(work_data(request, {"day", "page", "sort"}))


@require_GET
def work_page(request):
    data = work_data(request, {"day", "page"})
    for item in data["items"]:
        item["time"] = item["start"][11:16]
    return render(request, "work.html", {"title": "Work", "work": data})


def quote_inputs(actor, job_id, payload):
    """Read-only inputs for B's pricing function. Never load evidence or trust client rates."""
    require_role(actor, "F")
    if not isinstance(payload, dict) or set(payload) != {"final", "idle", "acres"}:
        raise Problem(400, "malformed", "Supply final, idle and acres.")
    if type(job_id) is not int or not 0 < job_id <= 2**63 - 1:
        raise Problem(404, "not_found", "Job unavailable.")
    job = Job.objects.filter(pk=job_id, operator=actor).values(
        "state", "initial", "request__state", "request__service", "request__rate"
    ).first()
    if not job:
        raise Problem(404, "not_found", "Job unavailable.")
    if job["state"] != "running" or job["request__state"] != "running":
        raise Problem(409, "already_closed", "Visit is no longer running.")
    readings = QuoteForm(payload, initial=job["initial"]).validated()
    return {**readings, "initial": job["initial"], "service": job["request__service"],
            "rate": job["request__rate"]}


def post_work(visit):
    # B19 has no implementation on main yet. Never commit an unbilled completion.
    raise Problem(503, "unavailable", "Posting is unavailable. The visit remains open.")
