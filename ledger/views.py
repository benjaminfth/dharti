from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from desk.models import EquipmentType, Farmer
from desk.views import filters, frontend_assets, invalid
from field.views import json_body
from shared.errors import Problem
from shared.permissions import require_role

from .obligations import commitment_context, reminder_rows
from .models import Charge, Attempt, Credit
from .credit import village_exposure
from .receivables import ZERO, balances, record_payment, scoped_charges


def page_params(request, extra=()):
    params = filters(request, {"page", "sort", *extra})
    page = params.get("page", "1")
    sort = params.get("sort", "id")
    if not page.isascii() or not page.isdigit() or not 1 <= int(page) <= 2147483647:
        invalid()
    if sort not in ("id", "-id"):
        invalid()
    return params, int(page), sort


def paged(rows, page):
    start = (page - 1) * 25
    items = list(rows[start:start + 26])
    return items[:25], len(items) > 25


def valid_id(pk):
    if not 0 < pk < 2**63:
        raise Problem(404, "not_found", "Record unavailable.")


def billing_page(request, role, title, data):
    return render(request, "dashboard.html", {
        "title": title, "assets": frontend_assets(),
        "dashboard": {"billing": data, "role": role, "username": request.user.username,
                      "expires": request.session.get_expiry_date()},
    })


@require_GET
def collections(request, api=False):
    role = require_role(request.user, "FDO")
    _, page, sort = page_params(request)
    rows = balances(scoped_charges(request.user)).filter(due__gt=ZERO).order_by(sort)
    rows, more = paged(rows.values("id", "job_id", "request__farmer_id", "due"), page)
    data = {"page": page, "has_more": more, "items": [
        {"id": row["id"], "job": row["job_id"], "farmer": row["request__farmer_id"],
         "due": f'{row["due"]:.2f}'} for row in rows
    ]}
    if not api:
        if role in "DO":
            data["reminders"] = reminder_rows(timezone.localdate())
        if role == "O":
            data["commitments"] = commitment_context()
        attempts = Attempt.objects.filter(charge_id__in=[row["id"] for row in data["items"]],
                                          state__in=["creating", "ready", "review"]).order_by("id")
        if role == "F":
            blocked = set(attempts.values_list("charge_id", flat=True))
            data["items"] = [dict(row, blocked=row["id"] in blocked) for row in data["items"]]
        else:
            import os
            by_charge = {attempt.charge_id: attempt for attempt in attempts}
            for row in data["items"]:
                attempt = by_charge.get(row["id"])
                if attempt:
                    row["checkout"] = dict(id=attempt.pk, state=attempt.state,
                                           order_id=attempt.order_id, amount=int(attempt.amount * 100))
            key = os.environ.get("RAZORPAY_KEY_ID", "")
            data["test_key"] = key if key.startswith("rzp_test_") else None
    return JsonResponse(data) if api else billing_page(request, role, "Collections",
                                                        {"kind": "collections", **data})


@require_GET
def bills(request, api=False):
    role = require_role(request.user, "DO")
    params, page, sort = page_params(request, ("q", "village"))
    rows = balances(Charge.objects.all())
    if "q" in params:
        rows = rows.filter(request__farmer__name__icontains=params["q"])
    if "village" in params:
        village = params["village"]
        if not village.isascii() or not village.isdigit() or not 0 < int(village) < 2**63:
            invalid()
        rows = rows.filter(request__farmer__village_id=int(village))
    order = "-request__farmer_id" if sort == "-id" else "request__farmer_id"
    groups = rows.values("request__farmer_id", "request__farmer__name", "request__farmer__village__name")
    rows, more = paged(groups.annotate(total=Sum("due")).order_by(order), page)
    data = {"page": page, "has_more": more, "items": [
        {"farmer": row["request__farmer_id"], "name": row["request__farmer__name"],
         "village": row["request__farmer__village__name"], "due": f'{max(ZERO, row["total"]):.2f}',
         "credit": f'{max(ZERO, -row["total"]):.2f}'} for row in rows
    ]}
    if not api:
        data["villages"] = village_exposure()
    return JsonResponse(data) if api else billing_page(request, role, "Farmer bills",
                                                        {"kind": "bills", **data})


@require_GET
def statement(request, id, api=False):
    role = require_role(request.user, "DO")
    filters(request, set())
    valid_id(id)
    farmer = Farmer.objects.filter(pk=id).first()
    if not farmer:
        raise Problem(404, "not_found", "Farmer unavailable.")
    qs = Charge.objects.filter(request__farmer=farmer).select_related(
        "request", "job", "village",
    ).defer("job__photo").order_by("id")
    type_names = dict(EquipmentType.objects.values_list("code", "name"))

    def label(code):
        if not code:
            return "Farm service"
        return type_names.get(code) or code.replace("_", " ").title()

    if api:
        return JsonResponse({"items": [
            {"id": charge.pk, "job": charge.job_id, "description": label(charge.request.service),
             "rate": f"{charge.rate:.2f}", "amount": f"{charge.amount:.2f}",
             "paid": f"{charge.paid:.2f}", "due": f"{charge.due:.2f}"}
            for charge in balances(qs)
        ]})

    lines = []
    total = received = ZERO
    for charge in qs.prefetch_related("receipt_set"):
        receipts = sorted(charge.receipt_set.all(), key=lambda receipt: receipt.pk)
        paid = sum((receipt.amount for receipt in receipts), ZERO)
        total += charge.amount
        received += paid
        job = charge.job
        credit = Credit.objects.filter(request=charge.request).first()
        lines.append({
            "request": charge.request_id,
            "due_date": (credit.due if credit else timezone.localdate(charge.created_at)).isoformat(),
            "note": credit.note if credit else "",
            "job": f"JOB-{job.pk:06d}" if job else f"LOAN-{charge.request_id:06d}",
            "bill": f"BILL-{charge.pk:06d}",
            "service": ("Tool base" if charge.kind == "tool_base" else "Tool late"
                        if charge.kind == "tool_late" else label(charge.request.service)),
            "date": timezone.localdate(job.end).isoformat() if job else timezone.localdate(charge.created_at).isoformat(),
            "village": charge.village.name,
            "hours": f"{job.final - job.initial - job.idle:f}" if job else "0",
            "acres": f"{job.acres:f}" if job else "0",
            "quantity": f"{charge.quantity:f}", "rate": f"{charge.rate:.2f}",
            "unit": "day" if not job else charge.unit,
            "amount": f"{charge.amount:.2f}", "due": f"{charge.amount - paid:.2f}",
            "receipts": [{"reference": f"REC-{receipt.pk:06d}",
                          "method": {"razorpay_test": "Razorpay Test", "upi": "UPI",
                                     "cash": "Cash"}[receipt.method],
                          "amount": f"{receipt.amount:.2f}"} for receipt in receipts],
        })
    data = {"farmer": farmer.name, "date": timezone.localdate().isoformat(), "lines": lines,
            "total": f"{total:.2f}", "received": f"{received:.2f}", "due": f"{total - received:.2f}"}
    return billing_page(request, role, "Farmer statement", {"kind": "statement", "statement": data})


@require_POST
@csrf_protect
def pay(request, id):
    require_role(request.user, "FDO")
    valid_id(id)
    return JsonResponse(record_payment(actor_id=request.user.pk, charge_id=id,
                                       token=request.headers.get("Idempotency-Key"),
                                       payload=json_body(request)))
