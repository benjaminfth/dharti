from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from desk.bundles import unavailable
from desk.models import Slot
from desk.views import filters, frontend_assets, invalid
from shared.permissions import require_role

from . import custody
from .custody import DEPOSIT, checkout, return_tool
from .models import Loan, Machine
from .queries import PAGE_SIZE, occupied_tools
from .views import json_body


def custody_list(params, now, *, details):
    today = timezone.localdate(now)
    page = params.get("page", "1")
    order = params.get("sort", "id")
    overdue = params.get("overdue", "false")
    if (not page.isascii() or not page.isdigit() or not 1 <= int(page) <= 2147483647
            or order not in ("id", "-id") or overdue not in ("true", "false")):
        invalid()
    page = int(page)
    search = params.get("q", "").strip()
    loans = Loan.objects.select_related("request__farmer", "machine__resource")
    if search:
        loans = loans.filter(Q(machine__resource__code__icontains=search)
                             | Q(request__farmer__name__icontains=search))
    if overdue == "true":
        loans = loans.filter(returned=None, due__lt=today)
    start = (page - 1) * PAGE_SIZE
    rows = list(loans.order_by(order)[start:start + PAGE_SIZE + 1])
    items = []
    for loan in rows[:PAGE_SIZE]:
        item = dict(id=loan.pk, code=loan.machine.resource.code,
                    farmer=loan.request.farmer_id, return_by=loan.due)
        if details:
            item.update(name=loan.request.farmer.name, issued=loan.issued,
                        outgoing=loan.out_condition, incoming=loan.in_condition,
                        returned=loan.returned, late=loan.late_days(today),
                        damage=loan.damage, refund=loan.refund)
        items.append(item)
    return dict(items=items, page=page, has_more=len(rows) > PAGE_SIZE)


@require_GET
def tools(request, *, api=False):
    role = require_role(request.user, "DO")
    params = filters(request, {"page", "sort", "q", "overdue"})
    now = custody.counter_time()
    data = custody_list(params, now, details=not api)
    if api:
        return JsonResponse(data)
    slots = Slot.objects.filter(
        released=None, request__state__in=["reserved", "out"], request__service="tool",
        resource__kind="tool", resource__active=True, start__lte=now, end__gt=now,
    ).select_related("resource", "request__farmer").order_by("id")
    search = params.get("q", "").strip()
    if search:
        slots = slots.filter(Q(resource__code__icontains=search)
                             | Q(request__farmer__name__icontains=search))
    slots = list(slots)
    issued = set(Loan.objects.filter(request_id__in=[slot.request_id for slot in slots])
                 .values_list("machine__resource_id", flat=True))
    slots = [slot for slot in slots if slot.resource_id not in issued]
    ids = [slot.resource_id for slot in slots]
    blocked = set(Machine.objects.filter(resource_id__in=ids, down=True)
                  .values_list("resource_id", flat=True)) | occupied_tools(ids)
    reservations = [
        dict(id=s.request_id, code=s.resource.code, name=s.request.farmer.name,
             until=timezone.localdate(s.end), blocked=s.resource_id in blocked) for s in slots
    ] if params.get("overdue") != "true" else []
    today = timezone.localdate(now)
    return render(request, "dashboard.html", {
        "title": "Tool counter", "assets": frontend_assets(),
        "dashboard": dict(role=role, username=request.user.username, today=today, day=today,
                          expires=request.session.get_expiry_date(), leads=None,
                          counter=dict(**data, reservations=reservations, deposit=DEPOSIT)),
    })


@require_POST
@csrf_protect
def issue(request, id):
    require_role(request.user, "DO")
    return JsonResponse(checkout(actor_id=request.user.pk, request_id=id,
                                 token=request.headers.get("Idempotency-Key"),
                                 payload=json_body(request)))


@require_POST
@csrf_protect
def receive(request, id):
    require_role(request.user, "DO")
    return JsonResponse(return_tool(actor_id=request.user.pk, loan_id=id,
                                    token=request.headers.get("Idempotency-Key"),
                                    payload=json_body(request)))
