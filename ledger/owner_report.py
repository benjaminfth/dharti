"""Owner period flows and closing balances, assembled from independent facts."""
import csv
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from io import StringIO

from django.http import HttpResponse, JsonResponse
from django.db.models import Q
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from desk.models import Resource
from desk.views import filters, frontend_assets, invalid
from field.models import Fill, Job, Loan, Machine, Service
from shared.permissions import require_role

from .models import Charge, Receipt, Wage

ZERO = Decimal("0.00")
PAISE = Decimal("0.01")
IST = timezone.get_default_timezone()
POWERED = ("tractor", "combine", "reaper")


def money(value):
    return f"{value.quantize(PAISE, rounding=ROUND_HALF_UP):.2f}"


def period_window(params, now):
    period = params.get("period", "today")
    if period not in ("today", "week", "season") or (period != "season" and "season" in params):
        invalid()
    today = timezone.localdate(now)
    if period == "today":
        start_day = today
    elif period == "week":
        start_day = today - timedelta(days=today.weekday())
    else:
        key = params.get("season")
        if key is None or len(key) != 4 or not key.isascii() or not key.isdigit():
            invalid()
        year = int(key)
        if year < 2 or year > 9997:
            invalid()
        start_day = date(year, 6, 1)
        if start_day > today:
            invalid()
    start = timezone.make_aware(datetime.combine(start_day, time.min), IST)
    if period == "season":
        end = min(now, timezone.make_aware(datetime.combine(date(year + 1, 6, 1), time.min), IST))
    else:
        end = now
    if end < start:
        invalid()
    return period, start, end


def report(params, now=None):
    now = now or timezone.now()
    period, start, end = period_window(params, now)
    resources = Resource.objects.filter(kind__in=(*POWERED, "rotavator", "drill", "tool")).order_by("code", "id")
    rows = {r.pk: {"machine": r.pk, "code": r.code, "kind": r.kind,
                   "billed": ZERO, "receipts": ZERO, "fuel": ZERO,
                   "service": ZERO, "wages": ZERO, "busy_hours": ZERO,
                   "attachment_hours": ZERO, "busy_days": 0} for r in resources}
    machine_resources = dict(Machine.objects.values_list("pk", "resource_id"))

    def add(queryset, field, amount, key):
        for machine_id, value in queryset.values_list(field, amount):
            resource_id = machine_resources.get(machine_id)
            if resource_id in rows:
                rows[resource_id][key] += value

    add(Charge.objects.filter(created_at__gte=start, created_at__lt=end), "machine_id", "amount", "billed")
    add(Receipt.objects.filter(created_at__gte=start, created_at__lt=end), "charge__machine_id", "amount", "receipts")
    add(Fill.objects.filter(created_at__gte=start, created_at__lt=end), "machine_id", "cost", "fuel")
    add(Service.objects.filter(created_at__gte=start, created_at__lt=end), "machine_id", "cost", "service")
    add(Wage.objects.filter(created_at__gte=start, created_at__lt=end), "job__machine_id", "amount", "wages")

    def clipped_hours(begin, finish):
        seconds = (min(finish, end) - max(begin, start)).total_seconds()
        return Decimal(str(max(0, seconds))) / Decimal("3600")

    for machine_id, attachment_id, begun, finished in Job.objects.filter(
            start__lt=end).filter(Q(end__gt=start) | Q(end__isnull=True)).values_list(
                "machine_id", "attachment_id", "start", "end"):
        hours = clipped_hours(begun, finished or end)
        resource_id = machine_resources.get(machine_id)
        if resource_id in rows:
            rows[resource_id]["busy_hours"] += hours
        if attachment_id in rows:
            rows[attachment_id]["attachment_hours"] += hours

    start_day, end_day = timezone.localdate(start), timezone.localdate(end)
    for machine_id, issued, returned in Loan.objects.filter(
            issued__lte=end_day).filter(Q(returned__gte=start_day) | Q(returned__isnull=True)).values_list(
                "machine_id", "issued", "returned"):
        resource_id = machine_resources.get(machine_id)
        if resource_id in rows:
            rows[resource_id]["busy_days"] += max(0, (min(returned or end_day + timedelta(days=1), end_day + timedelta(days=1)) - max(issued, start_day)).days)

    denom = Decimal(str((end - start).total_seconds())) / Decimal("3600")
    days = max(0, (end_day - start_day).days + int(end > timezone.make_aware(datetime.combine(end_day, time.min), IST)))
    result = []
    for item in rows.values():
        cost = item["fuel"] + item["service"]
        contribution = item["billed"] - cost - item["wages"]
        busy = (item["busy_days"] if item["kind"] == "tool" else item["attachment_hours"]
                if item["kind"] in ("rotavator", "drill") else item["busy_hours"])
        base = Decimal(days) if item["kind"] == "tool" else denom
        result.append({"machine": item["machine"], "code": item["code"], "kind": item["kind"],
                       "billed": money(item["billed"]), "receipts": money(item["receipts"]),
                       "cost": money(cost), "wages": money(item["wages"]),
                       "contribution": money(contribution), "fuel": money(item["fuel"]),
                       "service": money(item["service"]),
                       "busy": money(Decimal(busy)), "available": money(base),
                       "busy_share": money(Decimal(busy) * 100 / base) if base else None,
                       "attachment_busy": money(item["attachment_hours"])})

    charges = Charge.objects.filter(created_at__lt=end).values_list("pk", "village__name", "amount")
    exposure = {}
    for charge_id, village, amount in charges:
        exposure.setdefault(village, ZERO)
        exposure[village] += amount
    for village, amount in Receipt.objects.filter(created_at__lt=end, charge__created_at__lt=end).values_list(
            "charge__village__name", "amount"):
        exposure[village] -= amount
    villages = [{"name": name, "due": money(max(ZERO, amount))} for name, amount in sorted(exposure.items())]
    wages = [{"id": pk, "amount": money(amount), "operator": operator}
             for pk, amount, operator in Wage.objects.filter(paid=None).values_list(
                 "pk", "amount", "job__operator__username").order_by("pk")]
    totals = {key: money(sum((Decimal(row[key]) for row in result), ZERO))
              for key in ("billed", "receipts", "cost", "wages", "contribution")}
    return {"period": period, "season": params.get("season"),
            "from": start.isoformat(), "to": end.isoformat(), "currency": "INR",
            "items": result, "totals": totals, "villages": villages, "unpaid_wages": wages}


@require_GET
def owner(request, api=False):
    require_role(request.user, "O")
    params = filters(request, {"period", "season"})
    data = report(params)
    if api:
        return JsonResponse({"items": [{key: row[key] for key in
                                         ("machine", "billed", "receipts", "cost", "wages")}
                                        for row in data["items"]]})
    return render(request, "dashboard.html", {
        "title": "Owner overview", "assets": frontend_assets(),
        "dashboard": {"owner_report": data, "role": "O", "expires": request.session.get_expiry_date()},
    })


@require_GET
def export(request):
    require_role(request.user, "O")
    data = report(filters(request, {"period", "season"}))
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Period flow", data["period"], data["from"], data["to"], "INR"])
    writer.writerow(["Asset", "Kind", "Billed INR", "Collected INR", "Fuel INR", "Service INR",
                     "Wages INR", "Contribution INR", "Busy", "Available", "Busy %"])
    for row in data["items"]:
        writer.writerow([row[key] for key in ("code", "kind", "billed", "receipts", "fuel",
                                              "service", "wages", "contribution", "busy",
                                              "available", "busy_share")])
    writer.writerow(["Period total", "", data["totals"]["billed"], data["totals"]["receipts"],
                     money(sum((Decimal(row["fuel"]) for row in data["items"]), ZERO)),
                     money(sum((Decimal(row["service"]) for row in data["items"]), ZERO)),
                     data["totals"]["wages"], data["totals"]["contribution"], "", "", ""])
    writer.writerow(["Closing village exposure INR", "as of " + data["to"]])
    for row in data["villages"]:
        writer.writerow([row["name"], row["due"]])
    response = HttpResponse(output.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="dharti-owner.csv"'
    return response
