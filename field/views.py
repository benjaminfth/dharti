import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from ledger.pricing import work_quote
from shared.errors import Problem
from shared.flows import quote_inputs
from shared.permissions import require_role
from shared.flows import quote_inputs
from ledger.pricing import work_quote

from .services import finish_visit, record_fuel, start_visit


def json_body(request):
    if request.content_type != "application/json":
        raise Problem(400, "malformed", "Send a JSON object.")
    try:
        return json.loads(request.body)
    except (ValueError, RecursionError) as exc:
        raise Problem(400, "malformed", "Send a JSON object.") from exc


@require_POST
@csrf_protect
def quote(request, id):
    terms = quote_inputs(request.user, id, json_body(request))
    return JsonResponse({"job": id, **work_quote(**terms)})


@require_POST
@csrf_protect
def fuel(request, id):
    require_role(request.user, "F")
    return JsonResponse(record_fuel(
        actor_id=request.user.pk, job_id=id,
        token=request.headers.get("Idempotency-Key"), payload=json_body(request),
    ))


@require_POST
@csrf_protect
def finish(request, id, *, complete, post_work):
    require_role(request.user, "F")
    if request.content_type != "multipart/form-data":
        raise Problem(400, "malformed", "Send multipart form data.")
    return JsonResponse(finish_visit(
        actor_id=request.user.pk, job_id=id, token=request.headers.get("Idempotency-Key"),
        data=request.POST, files=request.FILES, complete=complete, post_work=post_work,
    ))


@require_POST
@csrf_protect
def start(request, id, *, begin):
    require_role(request.user, "F")
    return JsonResponse(start_visit(
        actor_id=request.user.pk, request_id=id,
        token=request.headers.get("Idempotency-Key"), payload=json_body(request), begin=begin,
    ))


@require_POST
@csrf_protect
def quote(request, id):
    require_role(request.user, "F")
    terms = quote_inputs(request.user, id, json_body(request))
    return JsonResponse({"job": id, **work_quote(**terms)})


def records(actor):
    from .models import Job

    role = require_role(actor, "FDO")
    jobs = Job.objects.filter(state="signed")
    return jobs.filter(operator=actor) if role == "F" else jobs



@require_GET
def history(request):
    from django.core.paginator import Paginator
    from django.shortcuts import render

    jobs = records(request.user).defer("photo").select_related(
        "charge", "request__farmer", "request__plot__village", "operator",
        "machine__resource", "attachment").prefetch_related("fill_set").order_by("-end", "-pk")
    return render(request, "bills.html", {
        "title": "Job history", "page": Paginator(jobs, 20).get_page(request.GET.get("page")),
        "operator": require_role(request.user, "FDO") == "F",
    })


@require_GET
def proof(request, id):
    from django.http import HttpResponse
    from django.shortcuts import get_object_or_404

    job = get_object_or_404(records(request.user).only("photo"), pk=id)
    return HttpResponse(bytes(job.photo), content_type="image/jpeg")
