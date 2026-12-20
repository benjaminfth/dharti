"""Owner period flows and closing balances, assembled from independent facts."""
import csv
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from io import StringIO
import os

from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from desk.catalog import business
from desk.models import Resource
from desk.views import filters, frontend_assets, invalid, read_day
from field.models import Fill, Job, Loan, Machine, Service
from shared.permissions import require_role

from . import khata
from .models import Adjustment, Charge, Receipt, Wage

ZERO = Decimal("0.00")
PAISE = Decimal("0.01")
IST = timezone.get_default_timezone()
POWERED = ("tractor", "combine", "reaper")


def money(value):
    return f"{Decimal(value).quantize(PAISE, rounding=ROUND_HALF_UP):.2f}"


def period_window(params, now):
    period = params.get("period", "today")
    if period not in ("today", "week", "month", "season", "custom"):
        invalid()
    if period != "season" and "season" in params:
        invalid()
    if period != "custom" and ("from" in params or "to" in params):
        invalid()

    today = timezone.localdate(now)
    if period == "today":
        start_day = today
        end = now
    elif period == "week":
        start_day = today - timedelta(days=today.weekday())
        end = now
    elif period == "month":
        start_day = today.replace(day=1)
        end = now
    elif period == "season":
        key = params.get("season")
        if key is None or len(key) != 4 or not key.isascii() or not key.isdigit():
            invalid()
        year = int(key)
        if year < 2 or year > 9997:
            invalid()
        start_day = date(year, 6, 1)
        if start_day > today:
            invalid()
        end = min(now, timezone.make_aware(datetime.combine(date(year + 1, 6, 1), time.min), IST))
    else:
        from_val = params.get("from")
        to_val = params.get("to")
        if not from_val or not to_val:
            invalid()
        start_day = read_day(from_val)
        end_day = read_day(to_val)
        if start_day > end_day or (end_day - start_day).days > 3660:
            invalid()
        end = min(now, timezone.make_aware(datetime.combine(end_day + timedelta(days=1), time.min), IST))

    start = timezone.make_aware(datetime.combine(start_day, time.min), IST)
    if end < start:
        invalid()
    return period, start, end


def _bucket_key(dt, use_monthly):
    local_d = timezone.localdate(dt)
    if use_monthly:
        return local_d.strftime("%Y-%m"), local_d.strftime("%b %Y")
    return local_d.isoformat(), local_d.strftime("%d %b")


def _build_series(start, end, charges, receipts, fills, services, wages):
    start_day = timezone.localdate(start)
    end_day = timezone.localdate(end - timedelta(seconds=1)) if end > start else start_day
    span_days = (end_day - start_day).days + 1
    use_monthly = span_days > 45

    buckets = {}
    if use_monthly:
        cur = start_day.replace(day=1)
        while cur <= end_day:
            k = cur.strftime("%Y-%m")
            buckets[k] = {"label": cur.strftime("%b %Y"), "billed": ZERO, "receipts": ZERO, "cost": ZERO, "wages": ZERO}
            next_m = cur.month + 1
            cur = date(cur.year + (1 if next_m == 13 else 0), 1 if next_m == 13 else next_m, 1)
    else:
        for offset in range(span_days):
            d = start_day + timedelta(days=offset)
            buckets[d.isoformat()] = {"label": d.strftime("%d %b"), "billed": ZERO, "receipts": ZERO, "cost": ZERO, "wages": ZERO}

    def add_items(qs, amt_field, bucket_field):
        for dt, val in qs.values_list("created_at", amt_field):
            k, lbl = _bucket_key(dt, use_monthly)
            if k not in buckets:
                buckets[k] = {"label": lbl, "billed": ZERO, "receipts": ZERO, "cost": ZERO, "wages": ZERO}
            buckets[k][bucket_field] += val

    add_items(charges, "amount", "billed")
    add_items(receipts, "amount", "receipts")
    add_items(fills, "cost", "cost")
    add_items(services, "cost", "cost")
    add_items(wages, "amount", "wages")

    series = []
    for item in buckets.values():
        contrib = item["billed"] - item["cost"] - item["wages"]
        series.append({
            "label": item["label"],
            "billed": money(item["billed"]),
            "receipts": money(item["receipts"]),
            "cost": money(item["cost"]),
            "wages": money(item["wages"]),
            "contribution": money(contrib),
        })
    return series


def _recent_activity():
    events = []
    for pk, created_at, amt, kind, req_farmer, job_farmer, res_code in (
        Charge.objects.select_related("request__farmer", "job__request__farmer", "machine__resource")
        .order_by("-created_at", "-pk")[:8]
        .values_list("pk", "created_at", "amount", "kind", "request__farmer__name", "job__request__farmer__name", "machine__resource__code")
    ):
        farmer_name = job_farmer or req_farmer or res_code or "Farmer"
        events.append((created_at, {
            "ref": f"BILL-{pk:06d}",
            "date": created_at.isoformat(),
            "type": "Invoice",
            "party": farmer_name,
            "description": khata.CHARGE_KIND_LABELS.get(kind, kind),
            "amount": money(amt),
            "status": "Billed",
            "href": f"/finance/invoices/{pk}/",
        }))

    for pk, created_at, amt, method, charge_id, req_f, job_f in (
        Receipt.objects.select_related("charge__request__farmer", "charge__job__request__farmer")
        .order_by("-created_at", "-pk")[:8]
        .values_list("pk", "created_at", "amount", "method", "charge_id", "charge__request__farmer__name", "charge__job__request__farmer__name")
    ):
        events.append((created_at, {
            "ref": f"REC-{pk:06d}",
            "date": created_at.isoformat(),
            "type": "Collection",
            "party": job_f or req_f or "Farmer",
            "description": f"{method.replace('_', ' ').title()} payment",
            "amount": money(amt),
            "status": "Received",
            "href": f"/finance/invoices/{charge_id}/",
        }))

    for pk, created_at, cost, liters, res_code in (
        Fill.objects.select_related("machine__resource")
        .order_by("-created_at", "-pk")[:5]
        .values_list("pk", "created_at", "cost", "litres", "machine__resource__code")
    ):
        events.append((created_at, {
            "ref": f"FUEL-{pk:05d}",
            "date": created_at.isoformat(),
            "type": "Fuel",
            "party": res_code or "Machine",
            "description": f"Diesel fill ({liters} L)",
            "amount": money(cost),
            "status": "Expense",
            "href": "/fleet/",
        }))

    for pk, created_at, cost, res_code in (
        Service.objects.select_related("machine__resource")
        .order_by("-created_at", "-pk")[:5]
        .values_list("pk", "created_at", "cost", "machine__resource__code")
    ):
        events.append((created_at, {
            "ref": f"SVC-{pk:05d}",
            "date": created_at.isoformat(),
            "type": "Maintenance",
            "party": res_code or "Machine",
            "description": "Service & repair",
            "amount": money(cost),
            "status": "Expense",
            "href": "/fleet/",
        }))

    for pk, created_at, amt, paid, op_name in (
        Wage.objects.select_related("job__operator")
        .order_by("-created_at", "-pk")[:5]
        .values_list("pk", "created_at", "amount", "paid", "job__operator__username")
    ):
        events.append((created_at, {
            "ref": f"WAGE-{pk:05d}",
            "date": created_at.isoformat(),
            "type": "Wage",
            "party": op_name or "Operator",
            "description": "Operator job wage",
            "amount": money(amt),
            "status": "Paid" if paid else "Pending",
            "href": "/owner/finances/",
        }))

    events.sort(key=lambda item: item[0], reverse=True)
    return [row for _, row in events[:16]]


def report(params, now=None):
    now = now or timezone.now()
    period, start, end = period_window(params, now)
    resources = (
        Resource.objects.filter(kind__in=(*POWERED, "rotavator", "drill", "tool"))
        .select_related("equipment_type")
        .order_by("code", "id")
    )
    machine_meta = {
        m["resource_id"]: m
        for m in Machine.objects.values("pk", "resource_id", "down")
    }
    rows = {}
    for r in resources:
        m = machine_meta.get(r.pk)
        cat = r.equipment_type.name if r.equipment_type_id else r.kind.replace("_", " ").title()
        rows[r.pk] = {
            "machine": r.pk,
            "machine_pk": m["pk"] if m else None,
            "code": r.code,
            "name": f"{cat} · {r.code}",
            "kind": r.kind,
            "category": cat,
            "active": r.active,
            "down": bool(m["down"]) if m else False,
            "billed": ZERO,
            "receipts": ZERO,
            "fuel": ZERO,
            "service": ZERO,
            "wages": ZERO,
            "busy_hours": ZERO,
            "attachment_hours": ZERO,
            "busy_days": 0,
        }
    machine_resources = {r_id: r_id for r_id in []}
    for r_id, m in machine_meta.items():
        machine_resources[m["pk"]] = r_id

    charges_qs = Charge.objects.filter(created_at__gte=start, created_at__lt=end)
    receipts_qs = Receipt.objects.filter(created_at__gte=start, created_at__lt=end)
    fills_qs = Fill.objects.filter(created_at__gte=start, created_at__lt=end)
    services_qs = Service.objects.filter(created_at__gte=start, created_at__lt=end)
    wages_qs = Wage.objects.filter(created_at__gte=start, created_at__lt=end)

    def add(queryset, field, amount, key):
        for machine_id, value in queryset.values_list(field, amount):
            resource_id = machine_resources.get(machine_id)
            if resource_id in rows:
                rows[resource_id][key] += value

    add(charges_qs, "machine_id", "amount", "billed")
    add(receipts_qs, "charge__machine_id", "amount", "receipts")
    add(fills_qs, "machine_id", "cost", "fuel")
    add(services_qs, "machine_id", "cost", "service")
    add(wages_qs, "job__machine_id", "amount", "wages")

    def clipped_hours(begin, finish):
        seconds = (min(finish, end) - max(begin, start)).total_seconds()
        return Decimal(str(max(0, seconds))) / Decimal("3600")

    for machine_id, attachment_id, begun, finished in Job.objects.filter(
        start__lt=end
    ).filter(Q(end__gt=start) | Q(end__isnull=True)).values_list(
        "machine_id", "attachment_id", "start", "end"
    ):
        hours = clipped_hours(begun, finished or end)
        resource_id = machine_resources.get(machine_id)
        if resource_id in rows:
            rows[resource_id]["busy_hours"] += hours
        if attachment_id in rows:
            rows[attachment_id]["attachment_hours"] += hours

    start_day, end_day = timezone.localdate(start), timezone.localdate(end)
    for machine_id, issued, returned in Loan.objects.filter(
        issued__lte=end_day
    ).filter(Q(returned__gte=start_day) | Q(returned__isnull=True)).values_list(
        "machine_id", "issued", "returned"
    ):
        resource_id = machine_resources.get(machine_id)
        if resource_id in rows:
            rows[resource_id]["busy_days"] += max(
                0,
                (min(returned or end_day + timedelta(days=1), end_day + timedelta(days=1)) - max(issued, start_day)).days,
            )

    denom = Decimal(str((end - start).total_seconds())) / Decimal("3600")
    days = max(0, (end_day - start_day).days + int(end > timezone.make_aware(datetime.combine(end_day, time.min), IST)))
    result = []
    total_busy_h = ZERO
    total_avail_h = ZERO
    for item in rows.values():
        cost = item["fuel"] + item["service"]
        contribution = item["billed"] - cost - item["wages"]
        busy = (
            item["busy_days"] if item["kind"] == "tool"
            else item["attachment_hours"] if item["kind"] in ("rotavator", "drill")
            else item["busy_hours"]
        )
        base = Decimal(days) if item["kind"] == "tool" else denom
        if item["kind"] != "tool" and item["active"] and base > 0:
            total_busy_h += Decimal(busy)
            total_avail_h += base
        margin_pct = money(contribution * 100 / item["billed"]) if item["billed"] > 0 else None
        result.append({
            "machine": item["machine"],
            "machine_pk": item["machine_pk"],
            "code": item["code"],
            "name": item["name"],
            "kind": item["kind"],
            "category": item["category"],
            "active": item["active"],
            "down": item["down"],
            "billed": money(item["billed"]),
            "receipts": money(item["receipts"]),
            "cost": money(cost),
            "wages": money(item["wages"]),
            "contribution": money(contribution),
            "margin_pct": margin_pct,
            "fuel": money(item["fuel"]),
            "service": money(item["service"]),
            "busy": money(Decimal(busy)),
            "available": money(base),
            "busy_share": money(Decimal(busy) * 100 / base) if base else None,
            "attachment_busy": money(item["attachment_hours"]),
        })

    # Legacy village exposure at period cutoff (kept for CSV export compatibility)
    charges_cutoff = Charge.objects.filter(created_at__lt=end).values_list("pk", "village__name", "amount")
    exposure = {}
    for _, village, amount in charges_cutoff:
        exposure.setdefault(village, ZERO)
        exposure[village] += amount
    for village, amount in Receipt.objects.filter(created_at__lt=end, charge__created_at__lt=end).values_list(
        "charge__village__name", "amount"
    ):
        exposure[village] = exposure.get(village, ZERO) - amount
    for village, kind, amount in Adjustment.objects.filter(
        state="approved", created_at__lt=end, charge__created_at__lt=end
    ).values_list("charge__village__name", "kind", "amount"):
        exposure.setdefault(village, ZERO)
        if kind in ("credit_note", "write_off"):
            exposure[village] -= amount
        elif kind in ("debit_adjustment", "payment_reversal", "write_off_reversal"):
            exposure[village] += amount
    villages = [{"name": name, "due": money(max(ZERO, amount))} for name, amount in sorted(exposure.items())]

    wages_unpaid = [
        {"id": pk, "amount": money(amount), "operator": operator}
        for pk, amount, operator in Wage.objects.filter(paid=None)
        .values_list("pk", "amount", "job__operator__username")
        .order_by("pk")
    ]
    unpaid_wages_total = sum((Decimal(w["amount"]) for w in wages_unpaid), ZERO)
    open_deposits = list(Loan.objects.filter(returned__isnull=True).values_list("deposit", flat=True))
    pending_deposits_total = sum(open_deposits, ZERO)

    total_billed = sum((Decimal(r["billed"]) for r in result), ZERO)
    total_receipts = sum((Decimal(r["receipts"]) for r in result), ZERO)
    total_fuel = sum((Decimal(r["fuel"]) for r in result), ZERO)
    total_service = sum((Decimal(r["service"]) for r in result), ZERO)
    total_cost = total_fuel + total_service
    total_wages = sum((Decimal(r["wages"]) for r in result), ZERO)
    total_contrib = total_billed - total_cost - total_wages
    margin_pct = money(total_contrib * 100 / total_billed) if total_billed > 0 else None
    utilization_pct = money(total_busy_h * 100 / total_avail_h) if total_avail_h > 0 else None

    # Authoritative point-in-time receivables & village dues from Digital Khata
    today_date = timezone.localdate(now)
    khata_overview = khata.receivables_overview(today=today_date)
    village_dues_data = khata.village_dues(today=today_date)

    # Period-issued invoice collection performance
    all_invs = khata.get_invoices(today=today_date)
    period_invs = [inv for inv in all_invs if start <= inv["created_at"] < end]
    period_invoiced = sum((inv["net_billed"] for inv in period_invs), ZERO)
    period_allocated_paid = sum((inv["paid"] for inv in period_invs), ZERO)
    period_inv_outstanding = sum((inv["outstanding"] for inv in period_invs), ZERO)
    period_inv_overdue = sum((inv["outstanding"] for inv in period_invs if inv["is_overdue"]), ZERO)
    period_coll_pct = money(period_allocated_paid * 100 / period_invoiced) if period_invoiced > 0 else "0.00"

    # Revenue by equipment type (period)
    type_buckets = {
        "Tractors & Rotavators": ZERO,
        "Seed Drills": ZERO,
        "Combine Harvesters": ZERO,
        "Straw Reapers": ZERO,
        "Small Tools": ZERO,
    }
    for row in result:
        k = row["kind"]
        val = Decimal(row["billed"])
        if k in ("tractor", "rotavator"):
            type_buckets["Tractors & Rotavators"] += val
        elif k == "drill":
            type_buckets["Seed Drills"] += val
        elif k == "combine":
            type_buckets["Combine Harvesters"] += val
        elif k == "reaper":
            type_buckets["Straw Reapers"] += val
        elif k == "tool":
            type_buckets["Small Tools"] += val

    totals = {
        "billed": money(total_billed),
        "receipts": money(total_receipts),
        "cost": money(total_cost),
        "wages": money(total_wages),
        "contribution": money(total_contrib),
    }
    kpis = {
        **totals,
        "fuel": money(total_fuel),
        "service": money(total_service),
        "margin_pct": margin_pct,
        "utilization_pct": utilization_pct,
        "outstanding": khata_overview["kpis"]["total_outstanding"],
        "overdue": khata_overview["kpis"]["total_overdue"],
        "overdue_count": khata_overview["kpis"]["overdue_invoices"],
        "farmers_with_dues": khata_overview["kpis"]["farmers_with_dues"],
    }

    return {
        "period": period,
        "season": params.get("season"),
        "from": start.isoformat(),
        "to": end.isoformat(),
        "currency": "INR",
        "business_name": business().name or "Dharti Agri Rentals",
        "test_mode": os.getenv("RAZORPAY_KEY_ID", "").startswith("rzp_test_"),
        "items": result,
        "totals": totals,
        "kpis": kpis,
        "villages": villages,
        "village_receivables": village_dues_data["villages"],
        "unpaid_wages": wages_unpaid,
        "obligations": {
            "unpaid_wages_count": len(wages_unpaid),
            "unpaid_wages_total": money(unpaid_wages_total),
            "pending_deposits_count": len(open_deposits),
            "pending_deposits_total": money(pending_deposits_total),
            "emi_available": False,
            "subsidy_available": False,
        },
        "analytics": {
            "series": _build_series(start, end, charges_qs, receipts_qs, fills_qs, services_qs, wages_qs),
            "cost_breakdown": [
                {"label": "Diesel", "amount": money(total_fuel)},
                {"label": "Operator Wages", "amount": money(total_wages)},
                {"label": "Maintenance & Repairs", "amount": money(total_service)},
            ],
            "collection_performance": {
                "period_collected": money(total_receipts),
                "period_invoiced": money(period_invoiced),
                "period_allocated_paid": money(period_allocated_paid),
                "period_outstanding": money(period_inv_outstanding),
                "period_overdue": money(period_inv_overdue),
                "period_collection_pct": period_coll_pct,
                "total_outstanding": khata_overview["kpis"]["total_outstanding"],
                "total_overdue": khata_overview["kpis"]["total_overdue"],
            },
            "revenue_by_type": [
                {"label": label, "amount": money(amt)} for label, amt in type_buckets.items()
            ],
        },
        "recent_activity": _recent_activity(),
    }


@require_GET
def owner(request, api=False):
    require_role(request.user, "O")
    params = filters(request, {"period", "season", "from", "to"})
    data = report(params)
    if api:
        return JsonResponse({
            "items": [
                {key: row[key] for key in ("machine", "billed", "receipts", "cost", "wages")}
                for row in data["items"]
            ]
        })
    return render(
        request,
        "dashboard.html",
        {
            "title": "Finance Overview",
            "assets": frontend_assets(),
            "dashboard": {
                "owner_report": data,
                "role": "O",
                "expires": request.session.get_expiry_date(),
            },
        },
    )


@require_GET
def export(request):
    require_role(request.user, "O")
    data = report(filters(request, {"period", "season", "from", "to"}))
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Period flow", data["period"], data["from"], data["to"], "INR"])
    writer.writerow([
        "Asset", "Kind", "Billed INR", "Collected INR", "Fuel INR",
        "Service INR", "Wages INR", "Contribution INR", "Busy", "Available", "Busy %",
        "Name", "Category", "Margin %",
    ])
    for row in data["items"]:
        writer.writerow([
            row[key] for key in (
                "code", "kind", "billed", "receipts", "fuel",
                "service", "wages", "contribution", "busy", "available", "busy_share",
                "name", "category", "margin_pct",
            )
        ])
    writer.writerow([
        "Period total", "", data["kpis"]["billed"], data["kpis"]["receipts"],
        data["kpis"]["fuel"], data["kpis"]["service"],
        data["kpis"]["wages"], data["kpis"]["contribution"], "", "",
        data["kpis"]["utilization_pct"] or "", "", "", data["kpis"]["margin_pct"] or "",
    ])
    writer.writerow([])
    writer.writerow(["Village Receivables (Current)", "Farmers with Dues", "Outstanding INR", "Overdue INR", "Collection %"])
    for v in data["village_receivables"]:
        writer.writerow([v["name"], v["farmers_with_dues"], v["outstanding"], v["overdue"], v["collection_pct"]])
    response = HttpResponse(output.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="dharti-owner.csv"'
    return response
