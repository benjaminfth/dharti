"""HTTP views, CSV/PDF exports and gated commands for the Digital Khata & AR module."""
import csv
from datetime import date
from decimal import Decimal
from io import StringIO

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST
from reportlab.lib.units import mm

from desk.farmer_billing import business_info, pdf_response
from desk.models import Farmer, Village
from desk.views import frontend_assets
from field.views import json_body
from shared.errors import Problem
from shared.permissions import require_role

from . import adjustments, khata, reminders
from .models import Charge, ReminderLog


def _parse_optional_date(raw, label="date"):
    if not raw:
        return None
    try:
        parsed = date.fromisoformat(raw)
        if parsed.isoformat() != raw:
            raise ValueError
        return parsed
    except (ValueError, TypeError):
        raise Problem(400, "malformed", f"Enter a valid {label} (YYYY-MM-DD).") from None


def _render_khata(request, role, title, view_name, data):
    today = timezone.localdate()
    return render(
        request,
        "dashboard.html",
        {
            "title": title,
            "assets": frontend_assets(),
            "dashboard": {
                "khata": {"view": view_name, **data},
                "role": role,
                "username": request.user.username,
                "today": today.isoformat(),
                "day": today.isoformat(),
                "expires": request.session.get_expiry_date().isoformat(),
            },
        },
    )


def _villages_list():
    return list(Village.objects.order_by("name", "pk").values("id", "name", "district"))


def _farmers_list():
    return list(Farmer.objects.order_by("name", "pk").values("id", "name", "village_id"))


def _valid_id(pk):
    if not 0 < pk < 2**63:
        raise Problem(404, "not_found", "Record unavailable.")


def _csv_response(filename, headers, rows):
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    resp = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


def _paginate(items, raw_page, per_page=25):
    try:
        page = int(raw_page or "1")
        if page < 1:
            raise ValueError
    except ValueError:
        raise Problem(400, "malformed", "Invalid page number.") from None
    start = (page - 1) * per_page
    chunk = items[start:start + per_page]
    total_pages = max(1, (len(items) + per_page - 1) // per_page)
    return {
        "items": chunk,
        "page": page,
        "total": len(items),
        "total_pages": total_pages,
        "has_prev": page > 1,
        "has_next": start + per_page < len(items),
    }


def _clean_filters(request):
    out = {}
    for k in ("q", "farmer", "village", "status", "overdue", "service",
              "from", "to", "due_from", "due_to", "min_due", "max_due",
              "sort", "group_by", "as_of", "source", "tab", "page"):
        val = (request.GET.get(k) or "").strip()
        if val:
            out[k] = val
    for dk in ("from", "to", "due_from", "due_to", "as_of"):
        if dk in out:
            _parse_optional_date(out[dk], dk)
    for mk in ("min_due", "max_due"):
        if mk in out:
            try:
                Decimal(out[mk])
            except Exception:
                raise Problem(400, "malformed", f"Invalid {mk} amount.") from None
    return out


@require_GET
def overview(request):
    role = require_role(request.user, "DO")
    data = khata.receivables_overview()
    return _render_khata(request, role, "Receivables Overview", "overview", data)


@require_GET
def farmers_view(request):
    role = require_role(request.user, "DO")
    params = _clean_filters(request)
    rows = khata.farmer_accounts(params)
    paged = _paginate(rows, params.get("page"))
    return _render_khata(
        request,
        role,
        "Farmer Accounts",
        "farmers",
        {
            **paged,
            "filters": params,
            "villages": _villages_list(),
        },
    )


@require_GET
def farmer_profile_view(request, id):
    role = require_role(request.user, "DO")
    _valid_id(id)
    farmer = Farmer.objects.select_related("village").filter(pk=id).first()
    if not farmer:
        raise Problem(404, "not_found", "Farmer unavailable.")
    params = _clean_filters(request)
    start = _parse_optional_date(params.get("from"), "from date")
    end = _parse_optional_date(params.get("to"), "to date")
    if start and end and start > end:
        raise Problem(400, "malformed", "Start date must be on or before end date.")

    ledger_data = khata.farmer_ledger(farmer, start=start, end=end, include_internal=True)
    _, raw_invs = khata.farmer_summary(farmer)
    invoices = [khata.serialize_invoice(i) for i in sorted(raw_invs, key=lambda r: (r["invoice_date"], r["id"]), reverse=True)]
    payments = []
    for inv in raw_invs:
        for r in inv["receipts"]:
            payments.append({
                "id": r.pk,
                "reference": khata.receipt_number(r.pk),
                "invoice_id": inv["id"],
                "invoice_number": inv["invoice_number"],
                "method": r.method,
                "provider_reference": r.reference or "",
                "amount": khata.fmt(r.amount),
                "created_at": r.created_at.isoformat(),
                "recorded_by": r.actor.username if r.actor_id else "System",
                "reversed": r.pk in inv["reversed_receipt_ids"],
            })
    payments.sort(key=lambda p: (p["created_at"], p["id"]), reverse=True)

    rem_hist = reminders.reminder_history({"farmer": str(farmer.pk)})["items"]
    credit_hist = [
        {
            "id": h.pk,
            "previous_limit": khata.fmt(h.previous_limit) if h.previous_limit is not None else None,
            "new_limit": khata.fmt(h.new_limit) if h.new_limit is not None else None,
            "reason": h.reason,
            "override_note": h.override_note,
            "actor": h.actor.username if h.actor_id else "System",
            "created_at": h.created_at.isoformat(),
        }
        for h in farmer.creditlimithistory_set.select_related("actor").order_by("-created_at", "-pk")[:30]
    ]
    write_offs = [
        {
            "id": a.pk,
            "reference": a.reference,
            "charge_id": a.charge_id,
            "invoice_number": khata.invoice_number(a.charge_id),
            "kind": a.kind,
            "kind_label": khata.ADJUSTMENT_LABELS.get(a.kind, a.kind),
            "amount": khata.fmt(a.amount),
            "effective_date": a.effective_date.isoformat(),
            "reason": a.reason,
            "notes": a.notes,
            "state": a.state,
            "actor": a.actor.username if a.actor_id else "System",
            "approved_by": a.approved_by.username if a.approved_by_id else None,
            "created_at": a.created_at.isoformat(),
        }
        for inv in raw_invs
        for a in inv["adjustments"]
    ]
    write_offs.sort(key=lambda w: (w["created_at"], w["id"]), reverse=True)

    return _render_khata(
        request,
        role,
        f"{farmer.name} · Digital Khata",
        "farmer_detail",
        {
            "ledger": ledger_data,
            "invoices": invoices,
            "payments": payments,
            "reminders": rem_hist,
            "credit_history": credit_hist,
            "write_offs": write_offs,
            "filters": params,
            "tab": params.get("tab", "overview"),
        },
    )


@require_GET
def farmer_statement_view(request, id):
    role = require_role(request.user, "DO")
    _valid_id(id)
    farmer = Farmer.objects.select_related("village").filter(pk=id).first()
    if not farmer:
        raise Problem(404, "not_found", "Farmer unavailable.")
    params = _clean_filters(request)
    start = _parse_optional_date(params.get("from"), "from date")
    end = _parse_optional_date(params.get("to"), "to date")
    if start and end and start > end:
        raise Problem(400, "malformed", "Start date must be on or before end date.")
    data = khata.farmer_ledger(farmer, start=start, end=end, include_internal=True)
    return _render_khata(
        request,
        role,
        f"Account Statement · {farmer.name}",
        "statement",
        {"ledger": data, "office": business_info(), "filters": params},
    )


@require_GET
def farmer_statement_csv(request, id):
    require_role(request.user, "DO")
    _valid_id(id)
    farmer = Farmer.objects.select_related("village").filter(pk=id).first()
    if not farmer:
        raise Problem(404, "not_found", "Farmer unavailable.")
    params = _clean_filters(request)
    start = _parse_optional_date(params.get("from"), "from date")
    end = _parse_optional_date(params.get("to"), "to date")
    data = khata.farmer_ledger(farmer, start=start, end=end, include_internal=True)
    rows = [
        ["Statement for", f"{farmer.name} ({data['farmer']['ref']})", farmer.phone, f"{farmer.village.name}, {farmer.village.district}"],
        ["Period", data["start"] or "All history", data["end"] or "Today", "Opening balance INR", data["opening_balance"]],
        [],
        ["Date", "Reference", "Type", "Invoice", "Description", "Debit INR", "Credit INR", "Running Balance INR", "Recorded By", "Audit Ref"],
    ]
    for e in data["entries"]:
        rows.append([
            e["effective_date"], e["reference"], e["txn_type"], e["invoice_number"],
            e["description"], e["debit"], e["credit"], e["running_balance"],
            e["recorded_by"], e["audit_ref"],
        ])
    rows.extend([
        [],
        ["Total Period Charges INR", data["period_charges"]],
        ["Total Period Payments INR", data["period_payments"]],
        ["Total Period Write-Offs INR", data["period_write_offs"]],
        ["Closing Outstanding INR", data["closing_balance"]],
    ])
    return _csv_response(f"khata-{data['farmer']['ref']}.csv", ["Dharti Agri Rentals — Digital Khata Statement"], rows)


@require_GET
def farmer_statement_pdf(request, id):
    require_role(request.user, "DO")
    _valid_id(id)
    farmer = Farmer.objects.select_related("village").filter(pk=id).first()
    if not farmer:
        raise Problem(404, "not_found", "Farmer unavailable.")
    params = _clean_filters(request)
    start = _parse_optional_date(params.get("from"), "from date")
    end = _parse_optional_date(params.get("to"), "to date")
    data = khata.farmer_ledger(farmer, start=start, end=end, include_internal=True)
    office = business_info()
    period_label = f"{data['start'] or 'All history'} to {data['end'] or timezone.localdate().isoformat()}"
    table_rows = [
        [e["effective_date"], e["reference"], e["txn_type"], e["description"], e["debit"], e["credit"], e["running_balance"]]
        for e in data["entries"]
    ] or [["—", "—", "—", "No transactions in this period", "0.00", "0.00", data["opening_balance"]]]
    sections = [
        ("brand", office["name"], f"Contact: {office['phone'] or '—'}"),
        ("title", f"FARMER ACCOUNT STATEMENT · {data['farmer']['ref']}"),
        ("paragraph", f"{farmer.name} · {farmer.phone} · {farmer.village.name}, {farmer.village.district}"),
        ("paragraph", f"Period: {period_label}    Generated: {timezone.localdate().isoformat()}", "Small"),
        ("table", ["Date", "Ref", "Type", "Description", "Debit", "Credit", "Balance"], table_rows,
         [21*mm, 24*mm, 24*mm, 49*mm, 20*mm, 20*mm, 22*mm]),
        ("summary", [
            ("Opening balance", f"INR {data['opening_balance']}"),
            ("Total charges (period)", f"INR {data['period_charges']}"),
            ("Total payments (period)", f"INR {data['period_payments']}"),
            ("Write-offs (period)", f"INR {data['period_write_offs']}"),
            ("Closing outstanding", f"INR {data['closing_balance']}"),
        ]),
    ]
    return pdf_response(f"STATEMENT-{data['farmer']['ref']}.pdf", "Account Statement", sections)


@require_GET
def invoices_view(request):
    role = require_role(request.user, "DO")
    params = _clean_filters(request)
    all_invs = khata.get_invoices()
    filtered = khata.filter_invoices(all_invs, params)
    paged = _paginate([khata.serialize_invoice(i) for i in filtered], params.get("page"))
    totals = {
        "count": len(filtered),
        "net_billed": khata.fmt(sum((i["net_billed"] for i in filtered), khata.ZERO)),
        "paid": khata.fmt(sum((i["paid"] for i in filtered), khata.ZERO)),
        "written_off": khata.fmt(sum((i["written_off"] for i in filtered), khata.ZERO)),
        "outstanding": khata.fmt(sum((i["outstanding"] for i in filtered), khata.ZERO)),
        "overdue": khata.fmt(sum((i["outstanding"] for i in filtered if i["is_overdue"]), khata.ZERO)),
    }
    return _render_khata(
        request,
        role,
        "Outstanding Invoices",
        "invoices",
        {
            **paged,
            "totals": totals,
            "filters": params,
            "villages": _villages_list(),
            "farmers": _farmers_list(),
        },
    )


@require_GET
def invoice_detail_view(request, id):
    role = require_role(request.user, "DO")
    _valid_id(id)
    detail = khata.invoice_detail(id)
    if not detail:
        raise Problem(404, "not_found", "Invoice unavailable.")
    return _render_khata(
        request,
        role,
        f"Invoice {detail['invoice_number']}",
        "invoice_detail",
        {"invoice": detail},
    )


@require_GET
def invoice_pdf(request, id):
    from desk.farmer_billing import invoice_data
    from desk.invoice_pdf import build_invoice_pdf
    from ledger.models import Charge
    require_role(request.user, "DO")
    _valid_id(id)
    charge = (
        Charge.objects.select_related(
            "request__farmer__village", "request__plot", "request__order",
            "job__request__farmer__village", "job__request__plot", "job__request__order",
            "job__machine__resource", "village",
        )
        .filter(pk=id)
        .first()
    )
    if not charge:
        raise Problem(404, "not_found", "Invoice unavailable.")
    invoice = invoice_data(charge)
    pdf_bytes = build_invoice_pdf(invoice, business_info())
    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="Dharti_Invoice_{invoice["invoice_number"]}.pdf"'
    return resp


@require_GET
def villages_view(request):
    role = require_role(request.user, "DO")
    params = _clean_filters(request)
    data = khata.village_dues(params)
    return _render_khata(
        request,
        role,
        "Village-wise Dues",
        "villages",
        {**data, "filters": params},
    )


@require_GET
def villages_csv(request):
    require_role(request.user, "DO")
    params = _clean_filters(request)
    data = khata.village_dues(params)
    headers = [
        "Village", "District", "Registered Farmers", "Farmers With Dues",
        "Net Billed INR", "Payments Received INR", "Written Off INR",
        "Outstanding INR", "Overdue INR", "Collection %", "Oldest Outstanding Invoice",
    ]
    rows = [
        [
            v["name"], v["district"], v["registered_farmers"], v["farmers_with_dues"],
            v["net_billed"], v["paid"], v["written_off"], v["outstanding"],
            v["overdue"], v["collection_pct"],
            v["oldest_outstanding"]["invoice_number"] if v["oldest_outstanding"] else "",
        ]
        for v in data["villages"]
    ]
    return _csv_response("dharti-village-dues.csv", headers, rows)


@require_GET
def village_detail_view(request, id):
    role = require_role(request.user, "DO")
    _valid_id(id)
    village = Village.objects.filter(pk=id).first()
    if not village:
        raise Problem(404, "not_found", "Village unavailable.")
    params = _clean_filters(request)
    params["village"] = str(id)
    farmers = khata.farmer_accounts(params)
    v_summary = next((v for v in khata.village_dues(params)["villages"] if v["id"] == id), None)
    return _render_khata(
        request,
        role,
        f"{village.name} · Village Receivables",
        "village_detail",
        {
            "village": {"id": village.pk, "name": village.name, "district": village.district},
            "summary": v_summary,
            "farmers": farmers,
            "filters": params,
        },
    )


@require_GET
def ageing_view(request):
    role = require_role(request.user, "DO")
    params = _clean_filters(request)
    group_by = params.get("group_by", "farmer")
    if group_by not in ("farmer", "village", "invoice"):
        raise Problem(400, "malformed", "Group by farmer, village or invoice.")
    as_of_day = _parse_optional_date(params.get("as_of"), "as-of date")
    data = khata.ageing_report(group_by=group_by, as_of_day=as_of_day, params=params)
    return _render_khata(
        request,
        role,
        "Receivables Ageing Report",
        "ageing",
        {**data, "filters": params, "villages": _villages_list()},
    )


@require_GET
def ageing_csv(request):
    require_role(request.user, "DO")
    params = _clean_filters(request)
    group_by = params.get("group_by", "farmer")
    if group_by not in ("farmer", "village", "invoice"):
        raise Problem(400, "malformed", "Invalid group_by.")
    as_of_day = _parse_optional_date(params.get("as_of"), "as-of date")
    data = khata.ageing_report(group_by=group_by, as_of_day=as_of_day, params=params)
    headers = [group_by.title(), "Detail", *[b["label"] for b in data["bucket_meta"]], "Total Outstanding", "Total Overdue", "Overdue %"]
    rows = [
        [r["label"], r["sublabel"], *[r["buckets"][b["key"]] for b in data["bucket_meta"]], r["outstanding"], r["overdue"], r["overdue_pct"]]
        for r in data["rows"]
    ]
    rows.append(["TOTAL", "", *[data["totals"][b["key"]] for b in data["bucket_meta"]], data["total_outstanding"], data["total_overdue"], data["overdue_pct"]])
    return _csv_response(f"dharti-ageing-{group_by}-{data['as_of']}.csv", headers, rows)


@require_GET
def reminders_view(request):
    role = require_role(request.user, "DO")
    params = _clean_filters(request)
    data = reminders.reminder_history(params)
    return _render_khata(
        request,
        role,
        "Reminder History",
        "reminders",
        {**data, "filters": params},
    )


@require_GET
def credit_view(request):
    role = require_role(request.user, "DO")
    data = khata.credit_management_overview()
    return _render_khata(request, role, "Credit Management", "credit", data)


@require_GET
def write_offs_view(request):
    role = require_role(request.user, "DO")
    data = khata.write_offs_overview()
    return _render_khata(request, role, "Write-Offs & Adjustments", "write_offs", data)


@require_POST
@csrf_protect
def remind_invoice_cmd(request, id):
    require_role(request.user, "DO")
    _valid_id(id)
    body = json_body(request) if request.body else {}
    language = body.get("language") if isinstance(body, dict) else None
    base_url = request.build_absolute_uri("/").rstrip("/")
    res = reminders.send_invoice_reminder(
        actor_id=request.user.pk,
        charge_id=id,
        token=request.headers.get("Idempotency-Key"),
        language=language,
        base_url=base_url,
    )
    return JsonResponse(res)


@require_POST
@csrf_protect
def remind_farmer_cmd(request, id):
    require_role(request.user, "DO")
    _valid_id(id)
    body = json_body(request) if request.body else {}
    language = body.get("language") if isinstance(body, dict) else None
    base_url = request.build_absolute_uri("/").rstrip("/")
    res = reminders.send_farmer_reminder(
        actor_id=request.user.pk,
        farmer_id=id,
        token=request.headers.get("Idempotency-Key"),
        language=language,
        base_url=base_url,
    )
    return JsonResponse(res)


@require_POST
@csrf_protect
def remind_bulk_cmd(request):
    require_role(request.user, "DO")
    body = json_body(request)
    if not isinstance(body, dict) or not isinstance(body.get("farmer_ids"), list):
        raise Problem(400, "malformed", "Supply farmer_ids list.")
    farmer_ids = [fid for fid in body["farmer_ids"] if type(fid) is int and 0 < fid < 2**63]
    if not farmer_ids:
        raise Problem(422, "invalid_farmers", "Select at least one farmer.")
    base_url = request.build_absolute_uri("/").rstrip("/")
    res = reminders.send_bulk_reminders(
        actor_id=request.user.pk,
        farmer_ids=farmer_ids,
        token=request.headers.get("Idempotency-Key"),
        language=body.get("language"),
        base_url=base_url,
    )
    return JsonResponse(res)


@require_POST
@csrf_protect
def remind_village_cmd(request, id):
    require_role(request.user, "DO")
    _valid_id(id)
    body = json_body(request) if request.body else {}
    language = body.get("language") if isinstance(body, dict) else None
    base_url = request.build_absolute_uri("/").rstrip("/")
    res = reminders.send_village_reminders(
        actor_id=request.user.pk,
        village_id=id,
        token=request.headers.get("Idempotency-Key"),
        language=language,
        base_url=base_url,
    )
    return JsonResponse(res)


@require_POST
@csrf_protect
def update_policy_cmd(request):
    require_role(request.user, "O")
    res = reminders.update_reminder_policy(
        actor_id=request.user.pk,
        token=request.headers.get("Idempotency-Key"),
        payload=json_body(request),
    )
    return JsonResponse(res)


@require_POST
@csrf_protect
def adjustment_cmd(request, id):
    require_role(request.user, "O")
    _valid_id(id)
    res = adjustments.create_adjustment(
        actor_id=request.user.pk,
        charge_id=id,
        token=request.headers.get("Idempotency-Key"),
        payload=json_body(request),
    )
    return JsonResponse(res)


@require_POST
@csrf_protect
def write_off_cmd(request, id):
    require_role(request.user, "DO")
    _valid_id(id)
    res = adjustments.submit_write_off(
        actor_id=request.user.pk,
        charge_id=id,
        token=request.headers.get("Idempotency-Key"),
        payload=json_body(request),
    )
    return JsonResponse(res)


@require_POST
@csrf_protect
def decide_write_off_cmd(request, id, decision):
    require_role(request.user, "O")
    _valid_id(id)
    res = adjustments.decide_write_off(
        actor_id=request.user.pk,
        adjustment_id=id,
        decision=decision,
        token=request.headers.get("Idempotency-Key"),
        payload=json_body(request) if request.body else {},
    )
    return JsonResponse(res)


@require_POST
@csrf_protect
def reverse_write_off_cmd(request, id):
    require_role(request.user, "O")
    _valid_id(id)
    res = adjustments.reverse_write_off(
        actor_id=request.user.pk,
        adjustment_id=id,
        token=request.headers.get("Idempotency-Key"),
        payload=json_body(request),
    )
    return JsonResponse(res)


@require_POST
@csrf_protect
def recover_write_off_cmd(request, id):
    require_role(request.user, "O")
    _valid_id(id)
    res = adjustments.recover_write_off(
        actor_id=request.user.pk,
        adjustment_id=id,
        token=request.headers.get("Idempotency-Key"),
        payload=json_body(request),
    )
    return JsonResponse(res)


@require_POST
@csrf_protect
def credit_limit_cmd(request, id):
    require_role(request.user, "O")
    _valid_id(id)
    res = adjustments.update_credit_limit(
        actor_id=request.user.pk,
        farmer_id=id,
        token=request.headers.get("Idempotency-Key"),
        payload=json_body(request),
    )
    return JsonResponse(res)
