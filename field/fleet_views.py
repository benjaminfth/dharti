"""Views for Fleet Management Overview, Equipment Details, Fuel Logs, and Spare Parts Inventory."""
import json
from decimal import Decimal

from django.db.models import Sum
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from shared.errors import Problem
from shared.permissions import require_role
from . import fleet_services as fs
from .models import Fill, Machine, Movement, Part, Service


def _json_body(request):
    if request.content_type != "application/json":
        raise Problem(400, "malformed", "Send a JSON object.")
    try:
        data = json.loads(request.body)
    except (ValueError, RecursionError) as exc:
        raise Problem(400, "malformed", "Send a JSON object.") from exc
    if not isinstance(data, dict):
        raise Problem(400, "malformed", "Send a JSON object.")
    return data


@require_GET
def overview(request):
    require_role(request.user, "MDO")
    ctx = fs.overview_context()
    return render(request, "fleet_overview.html", {"title": "Fleet overview", **ctx})


@require_GET
def machine_detail(request, id):
    role = require_role(request.user, "MDO")
    tab = request.GET.get("tab", "overview").strip()
    if tab not in ("overview", "hours", "jobs", "fuel", "maintenance", "breakdowns", "finance"):
        tab = "overview"
    ctx = fs.machine_detail_context(
        id,
        from_str=request.GET.get("from", ""),
        to_str=request.GET.get("to", ""),
        job_status=request.GET.get("job_status", ""),
        job_q=request.GET.get("job_q", ""),
    )
    if not ctx:
        raise Http404("Machine not found.")
    return render(request, "fleet_machine_detail.html", {
        "title": f"{ctx['machine'].resource.code} · Fleet",
        "tab": tab,
        "can_edit": role in ("O", "M"),
        "can_schedule": role in ("O", "M", "D"),
        **ctx,
    })


@require_GET
def fuel_logs(request):
    role = require_role(request.user, "MDO")
    start_day, end_day, start_dt, end_dt = fs._date_window(request.GET.get("from", ""), request.GET.get("to", ""))
    machine_filter = request.GET.get("machine", "").strip()
    qs = Fill.objects.filter(created_at__gte=start_dt, created_at__lt=end_dt).select_related(
        "machine__resource", "job", "recorded_by",
    ).order_by("-created_at", "-pk")
    if machine_filter.isdigit():
        qs = qs.filter(machine_id=int(machine_filter))
    fills = list(qs[:200])
    total_litres = sum((f.litres for f in fills), Decimal("0"))
    total_cost = sum((f.cost for f in fills), fs.ZERO)
    avg_price = (total_cost / total_litres).quantize(fs.PAISE) if total_litres > 0 else fs.ZERO
    machines = list(Machine.objects.select_related("resource").order_by("resource__code"))
    return render(request, "fleet_fuel.html", {
        "title": "Fuel logs",
        "fills": fills,
        "total_litres": total_litres,
        "total_cost": total_cost,
        "avg_price": avg_price,
        "from_date": start_day.isoformat(),
        "to_date": end_day.isoformat(),
        "machine_filter": machine_filter,
        "machines": machines,
        "can_add": role in ("O", "M", "D"),
    })


@require_GET
def inventory(request):
    role = require_role(request.user, "MDO")
    q = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "").strip()
    parts = list(Part.objects.annotate(balance=Sum("movement__delta", default=0)).order_by("sku"))
    in_stock = low_stock = out_of_stock = 0
    total_value = fs.ZERO
    rows = []
    for p in parts:
        p.status = fs.stock_status(p.balance, p.minimum)
        if p.active:
            total_value += Decimal(max(0, p.balance)) * p.unit_cost
            if p.status == "out_of_stock":
                out_of_stock += 1
            elif p.status == "low_stock":
                low_stock += 1
            else:
                in_stock += 1
        if status_filter and p.status != status_filter:
            continue
        if q and q.lower() not in f"{p.sku} {p.label} {p.category} {p.compatible_types}".lower():
            continue
        rows.append(p)
    return render(request, "fleet_inventory.html", {
        "title": "Spare parts inventory",
        "parts": rows,
        "total_parts": len([p for p in parts if p.active]),
        "in_stock": in_stock,
        "low_stock": low_stock,
        "out_of_stock": out_of_stock,
        "total_value": total_value,
        "q": q,
        "status_filter": status_filter,
        "can_manage": role in ("O", "M"),
    })


@require_GET
def part_detail(request, id):
    role = require_role(request.user, "MDO")
    part = get_object_or_404(Part.objects.annotate(balance=Sum("movement__delta", default=0)), pk=id)
    part.status = fs.stock_status(part.balance, part.minimum)
    movements = list(
        Movement.objects.filter(part=part)
        .select_related("service__machine__resource", "fault__machine__resource", "recorded_by")
        .order_by("-created_at", "-pk")[:100]
    )
    services = list(Service.objects.select_related("machine__resource").order_by("-pk")[:30])
    return render(request, "fleet_part_detail.html", {
        "title": f"{part.sku} · Inventory",
        "part": part,
        "movements": movements,
        "services": services,
        "can_manage": role in ("O", "M"),
    })


@require_POST
@csrf_protect
def adjust_meter_view(request, id):
    require_role(request.user, "OM")
    return JsonResponse(fs.adjust_meter(
        actor_id=request.user.pk, machine_id=id,
        token=request.headers.get("Idempotency-Key"), payload=_json_body(request),
    ))


@require_POST
@csrf_protect
def service_config_view(request, id):
    require_role(request.user, "OMD")
    return JsonResponse(fs.update_service_config(
        actor_id=request.user.pk, machine_id=id,
        token=request.headers.get("Idempotency-Key"), payload=_json_body(request),
    ))


@require_POST
@csrf_protect
def staff_fuel_view(request, id):
    require_role(request.user, "OMD")
    return JsonResponse(fs.record_staff_fuel(
        actor_id=request.user.pk, machine_id=id,
        token=request.headers.get("Idempotency-Key"), payload=_json_body(request),
    ))


@require_POST
@csrf_protect
def schedule_maintenance_view(request, id):
    require_role(request.user, "OMD")
    return JsonResponse(fs.schedule_maintenance(
        actor_id=request.user.pk, machine_id=id,
        token=request.headers.get("Idempotency-Key"), payload=_json_body(request),
    ))


@require_POST
@csrf_protect
def maintenance_action_view(request, id):
    require_role(request.user, "OMD")
    return JsonResponse(fs.update_maintenance_order(
        actor_id=request.user.pk, order_id=id,
        token=request.headers.get("Idempotency-Key"), payload=_json_body(request),
    ))


@require_POST
@csrf_protect
def repair_expense_view(request, id):
    require_role(request.user, "OM")
    return JsonResponse(fs.record_repair_expense(
        actor_id=request.user.pk, machine_id=id,
        token=request.headers.get("Idempotency-Key"), payload=_json_body(request),
    ))


@require_POST
@csrf_protect
def create_part_view(request):
    require_role(request.user, "OM")
    return JsonResponse(fs.create_part(
        actor_id=request.user.pk,
        token=request.headers.get("Idempotency-Key"), payload=_json_body(request),
    ))
