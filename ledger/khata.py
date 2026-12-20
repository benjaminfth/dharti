"""Digital Khata and Accounts Receivable read/calculation services.

Single source of truth over ledger.Charge, ledger.Receipt, ledger.Adjustment,
ledger.Credit, field.Loan (deposits kept separate from ordinary receivables),
desk.Farmer and desk.Village. Pure Decimal arithmetic throughout.
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Count, Q
from django.utils import timezone

from desk.models import Event, Farmer, Request, Village
from field.models import Loan

from .models import (
    Adjustment,
    Charge,
    Credit,
    CreditLimitHistory,
    CreditTermHistory,
    FarmerCreditLimit,
    Receipt,
    ReminderLog,
    ReminderPolicy,
)

ZERO = Decimal("0.00")
PAISE = Decimal("0.01")
HUNDRED = Decimal("100.00")

AGEING_BUCKETS = (
    ("not_due", "Not yet due"),
    ("d1_30", "1–30 days overdue"),
    ("d31_60", "31–60 days overdue"),
    ("d61_90", "61–90 days overdue"),
    ("d90_plus", "More than 90 days overdue"),
    ("no_due_date", "No due date assigned"),
)

SERVICE_LABELS = {
    "rotavator": "Tractor + Rotavator",
    "drill": "Seed Drill",
    "combine": "Combine Harvester",
    "reaper": "Straw Reaper",
    "tool": "Tool Rental",
}

CHARGE_KIND_LABELS = {
    "work": "Job invoice",
    "tool_base": "Equipment rental",
    "tool_late": "Late rental charge",
    "tool_damage": "Damage charge",
}

ADJUSTMENT_LABELS = {
    "credit_note": "Credit note",
    "debit_adjustment": "Billing adjustment",
    "payment_reversal": "Payment reversal",
    "write_off": "Bad debt write-off",
    "write_off_reversal": "Write-off reversal",
    "write_off_recovery": "Write-off recovery",
}


def q2(value):
    if value is None:
        return ZERO
    return Decimal(str(value)).quantize(PAISE, rounding=ROUND_HALF_UP)


def fmt(value):
    return f"{q2(value):.2f}"


def pct(part, whole):
    p, w = q2(part), q2(whole)
    if w <= ZERO:
        return ZERO
    return (p * HUNDRED / w).quantize(PAISE, rounding=ROUND_HALF_UP)


def period_bounds(start, end):
    zone = timezone.get_current_timezone()
    beginning = timezone.make_aware(datetime.combine(start, time.min), zone)
    ending = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min), zone)
    return beginning, ending


def as_of_cutoff(as_of_day):
    zone = timezone.get_current_timezone()
    return timezone.make_aware(datetime.combine(as_of_day + timedelta(days=1), time.min), zone)


def invoice_number(charge_id):
    return f"BILL-{charge_id:06d}"


def receipt_number(receipt_id):
    return f"REC-{receipt_id:06d}"


def farmer_ref(farmer_id):
    return f"FAR-{farmer_id:06d}"


def charge_request(charge):
    return charge.job.request if charge.job_id and charge.job else charge.request


def charge_farmer(charge):
    req = charge_request(charge)
    return req.farmer if req and req.farmer_id else None


def charge_service_key(charge):
    if charge.kind == "tool_base":
        return "tool"
    if charge.kind == "tool_late":
        return "tool_late"
    if charge.kind == "tool_damage":
        return "tool_damage"
    req = charge_request(charge)
    return req.service if req and req.service else "work"


def charge_description(charge):
    req = charge_request(charge)
    if charge.kind == "tool_base":
        return "Tool Rental"
    if charge.kind == "tool_late":
        return "Late Rental Charge"
    if charge.kind == "tool_damage":
        return "Equipment Damage Charge"
    if req and req.service:
        if req.service in SERVICE_LABELS:
            return SERVICE_LABELS[req.service]
        from desk.models import EquipmentType
        et_name = EquipmentType.objects.filter(code=req.service).values_list("name", flat=True).first()
        return et_name or req.service.replace("_", " ").title()
    return CHARGE_KIND_LABELS.get(charge.kind, "Farm service")


def ageing_bucket_key(due_date, outstanding, as_of_day):
    if outstanding <= ZERO:
        return None
    if due_date is None:
        return "no_due_date"
    days_overdue = (as_of_day - due_date).days
    if days_overdue <= 0:
        return "not_due"
    if days_overdue <= 30:
        return "d1_30"
    if days_overdue <= 60:
        return "d31_60"
    if days_overdue <= 90:
        return "d61_90"
    return "d90_plus"


def empty_buckets():
    return {key: ZERO for key, _ in AGEING_BUCKETS}


def _load_charge_bundle(charges_qs, *, as_of_day=None):
    """Bulk-load charges with receipts, adjustments and credit due dates (zero N+1)."""
    charges = list(
        charges_qs.select_related(
            "request__farmer__village",
            "request__plot",
            "job__request__farmer__village",
            "job__request__plot",
            "job__machine__resource",
            "village",
        ).defer("job__photo")
    )
    if not charges:
        return [], {}, {}, {}

    charge_ids = [c.pk for c in charges]
    request_ids = {charge_request(c).pk for c in charges if charge_request(c) is not None}

    receipts_qs = Receipt.objects.filter(charge_id__in=charge_ids).select_related("actor").order_by("created_at", "pk")
    adjs_qs = Adjustment.objects.filter(charge_id__in=charge_ids).select_related(
        "actor", "approved_by", "receipt"
    ).order_by("effective_date", "created_at", "pk")
    if as_of_day is not None:
        cutoff = as_of_cutoff(as_of_day)
        receipts_qs = receipts_qs.filter(created_at__lt=cutoff)
        adjs_qs = adjs_qs.filter(effective_date__lte=as_of_day)

    receipts_by_charge = defaultdict(list)
    for r in receipts_qs:
        receipts_by_charge[r.charge_id].append(r)

    adjs_by_charge = defaultdict(list)
    for a in adjs_qs:
        adjs_by_charge[a.charge_id].append(a)

    credits_by_request = {
        c.request_id: c for c in Credit.objects.filter(request_id__in=request_ids)
    }
    return charges, receipts_by_charge, adjs_by_charge, credits_by_request


def _compute_invoice(charge, receipts, adjustments, credit, today):
    req = charge_request(charge)
    farmer = req.farmer if req and req.farmer_id else None
    village = charge.village or (farmer.village if farmer else None)

    original = q2(charge.amount)
    credit_notes = ZERO
    debit_adjustments = ZERO
    payment_reversals = ZERO
    write_offs = ZERO
    write_off_reversals = ZERO
    write_off_recoveries = ZERO
    reversed_receipt_ids = set()

    for adj in adjustments:
        if adj.state != "approved":
            continue
        amt = q2(adj.amount)
        if adj.kind == "credit_note":
            credit_notes += amt
        elif adj.kind == "debit_adjustment":
            debit_adjustments += amt
        elif adj.kind == "payment_reversal":
            payment_reversals += amt
            if adj.receipt_id:
                reversed_receipt_ids.add(adj.receipt_id)
        elif adj.kind == "write_off":
            write_offs += amt
        elif adj.kind == "write_off_reversal":
            write_off_reversals += amt
        elif adj.kind == "write_off_recovery":
            write_off_recoveries += amt

    gross_paid = sum((q2(r.amount) for r in receipts), ZERO)
    valid_paid = gross_paid - payment_reversals
    net_billed = original + debit_adjustments - credit_notes
    net_written_off = max(ZERO, write_offs - write_off_reversals)
    outstanding = max(ZERO, net_billed - valid_paid - net_written_off)
    unallocated_credit = max(ZERO, valid_paid + net_written_off - net_billed)

    due_date = credit.due if credit else None
    cancelled = bool(req and req.state == "cancelled" and net_billed == ZERO)
    if cancelled:
        status = "Cancelled"
    elif net_billed == ZERO:
        status = "Cancelled" if credit_notes > ZERO else "Paid"
    elif outstanding == ZERO and net_written_off > ZERO and valid_paid < net_billed:
        status = "Written off"
    elif outstanding == ZERO:
        status = "Paid"
    elif valid_paid > ZERO:
        status = "Partially paid"
    else:
        status = "Unpaid"

    is_overdue = bool(
        outstanding > ZERO
        and due_date is not None
        and due_date < today
        and status not in ("Cancelled", "Written off", "Paid")
    )
    days_overdue = (today - due_date).days if is_overdue else 0
    bucket = ageing_bucket_key(due_date, outstanding, today)

    valid_receipt_dates = [
        timezone.localdate(r.created_at)
        for r in receipts
        if r.pk not in reversed_receipt_ids
    ]
    last_payment_date = max(valid_receipt_dates) if valid_receipt_dates else None

    return {
        "id": charge.pk,
        "charge": charge,
        "invoice_number": invoice_number(charge.pk),
        "request_id": req.pk if req else None,
        "job_id": charge.job_id,
        "job_number": f"JOB-{charge.job_id:06d}" if charge.job_id else None,
        "farmer_id": farmer.pk if farmer else None,
        "farmer_ref": farmer_ref(farmer.pk) if farmer else None,
        "farmer_name": farmer.name if farmer else "Unknown",
        "farmer_phone": farmer.phone if farmer else "",
        "farmer_language": farmer.language if farmer else "en",
        "village_id": village.pk if village else None,
        "village_name": village.name if village else "Unknown",
        "village_district": village.district if village else "",
        "kind": charge.kind,
        "kind_label": CHARGE_KIND_LABELS.get(charge.kind, charge.kind),
        "service_key": charge_service_key(charge),
        "service": charge_description(charge),
        "quantity": charge.quantity,
        "unit": charge.unit,
        "rate": q2(charge.rate),
        "invoice_date": timezone.localdate(charge.created_at),
        "created_at": charge.created_at,
        "due_date": due_date,
        "due_note": credit.note if credit else "",
        "original_amount": original,
        "credit_notes": credit_notes,
        "debit_adjustments": debit_adjustments,
        "billing_adjustments": debit_adjustments - credit_notes,
        "net_billed": net_billed,
        "gross_paid": gross_paid,
        "payment_reversals": payment_reversals,
        "paid": valid_paid,
        "written_off": net_written_off,
        "write_off_recoveries": write_off_recoveries,
        "outstanding": outstanding,
        "unallocated_credit": unallocated_credit,
        "status": status,
        "is_overdue": is_overdue,
        "days_overdue": days_overdue,
        "ageing_bucket": bucket,
        "last_payment_date": last_payment_date,
        "receipts": receipts,
        "reversed_receipt_ids": reversed_receipt_ids,
        "adjustments": adjustments,
    }


def serialize_invoice(inv):
    return {
        "id": inv["id"],
        "invoice_number": inv["invoice_number"],
        "request_id": inv["request_id"],
        "job_id": inv["job_id"],
        "job_number": inv["job_number"],
        "farmer_id": inv["farmer_id"],
        "farmer_ref": inv["farmer_ref"],
        "farmer_name": inv["farmer_name"],
        "village_id": inv["village_id"],
        "village_name": inv["village_name"],
        "kind": inv["kind"],
        "kind_label": inv["kind_label"],
        "service_key": inv["service_key"],
        "service": inv["service"],
        "quantity": f"{inv['quantity']:f}",
        "unit": inv["unit"],
        "rate": fmt(inv["rate"]),
        "invoice_date": inv["invoice_date"].isoformat(),
        "due_date": inv["due_date"].isoformat() if inv["due_date"] else None,
        "due_note": inv["due_note"],
        "original_amount": fmt(inv["original_amount"]),
        "credit_notes": fmt(inv["credit_notes"]),
        "debit_adjustments": fmt(inv["debit_adjustments"]),
        "billing_adjustments": fmt(inv["billing_adjustments"]),
        "net_billed": fmt(inv["net_billed"]),
        "gross_paid": fmt(inv["gross_paid"]),
        "payment_reversals": fmt(inv["payment_reversals"]),
        "paid": fmt(inv["paid"]),
        "written_off": fmt(inv["written_off"]),
        "write_off_recoveries": fmt(inv["write_off_recoveries"]),
        "outstanding": fmt(inv["outstanding"]),
        "unallocated_credit": fmt(inv["unallocated_credit"]),
        "status": inv["status"],
        "is_overdue": inv["is_overdue"],
        "days_overdue": inv["days_overdue"],
        "ageing_bucket": inv["ageing_bucket"],
        "last_payment_date": inv["last_payment_date"].isoformat() if inv["last_payment_date"] else None,
    }


def _charge_queryset(farmer=None, village_id=None, as_of_day=None):
    qs = Charge.objects.all()
    if farmer is not None:
        qs = qs.filter(Q(request__farmer=farmer) | Q(job__request__farmer=farmer))
    if village_id is not None:
        qs = qs.filter(
            Q(village_id=village_id)
            | Q(village__isnull=True, request__farmer__village_id=village_id)
        )
    if as_of_day is not None:
        qs = qs.filter(created_at__lt=as_of_cutoff(as_of_day))
    return qs.order_by("created_at", "pk")


def get_invoices(*, farmer=None, village_id=None, today=None, as_of_day=None):
    ref_day = as_of_day or today or timezone.localdate()
    qs = _charge_queryset(farmer=farmer, village_id=village_id, as_of_day=as_of_day)
    charges, receipts_by_charge, adjs_by_charge, credits_by_request = _load_charge_bundle(
        qs, as_of_day=as_of_day
    )
    return [
        _compute_invoice(
            c,
            receipts_by_charge[c.pk],
            adjs_by_charge[c.pk],
            credits_by_request.get(charge_request(c).pk) if charge_request(c) else None,
            ref_day,
        )
        for c in charges
    ]


def filter_invoices(invoices, params):
    rows = list(invoices)
    q = (params.get("q") or "").strip().casefold()
    if q:
        rows = [
            r for r in rows
            if q in f"{r['invoice_number']} {r['farmer_name']} {r['village_name']} {r['service']} {r['job_number'] or ''}".casefold()
        ]
    farmer_id = params.get("farmer")
    if farmer_id and str(farmer_id).isdigit():
        fid = int(farmer_id)
        rows = [r for r in rows if r["farmer_id"] == fid]
    village_id = params.get("village")
    if village_id and str(village_id).isdigit():
        vid = int(village_id)
        rows = [r for r in rows if r["village_id"] == vid]
    status = params.get("status")
    if status == "open":
        rows = [r for r in rows if r["outstanding"] > ZERO]
    elif status in ("Unpaid", "Partially paid", "Paid", "Written off", "Cancelled"):
        rows = [r for r in rows if r["status"] == status]
    overdue = params.get("overdue")
    if overdue == "yes":
        rows = [r for r in rows if r["is_overdue"]]
    elif overdue == "no":
        rows = [r for r in rows if r["outstanding"] > ZERO and not r["is_overdue"] and r["due_date"] is not None]
    elif overdue == "no_due_date":
        rows = [r for r in rows if r["outstanding"] > ZERO and r["due_date"] is None]
    service = params.get("service")
    if service:
        rows = [r for r in rows if r["service_key"] == service or r["kind"] == service]
    if params.get("from"):
        start = date.fromisoformat(params["from"])
        rows = [r for r in rows if r["invoice_date"] >= start]
    if params.get("to"):
        end = date.fromisoformat(params["to"])
        rows = [r for r in rows if r["invoice_date"] <= end]
    if params.get("due_from"):
        dstart = date.fromisoformat(params["due_from"])
        rows = [r for r in rows if r["due_date"] and r["due_date"] >= dstart]
    if params.get("due_to"):
        dend = date.fromisoformat(params["due_to"])
        rows = [r for r in rows if r["due_date"] and r["due_date"] <= dend]
    if params.get("min_due"):
        min_d = Decimal(params["min_due"])
        rows = [r for r in rows if r["outstanding"] >= min_d]
    if params.get("max_due"):
        max_d = Decimal(params["max_due"])
        rows = [r for r in rows if r["outstanding"] <= max_d]

    sort = params.get("sort", "newest")
    if sort == "oldest":
        rows.sort(key=lambda r: (r["invoice_date"], r["id"]))
    elif sort == "due_high":
        rows.sort(key=lambda r: (r["outstanding"], r["days_overdue"], r["id"]), reverse=True)
    elif sort == "overdue_high":
        rows.sort(key=lambda r: (r["days_overdue"], r["outstanding"], r["id"]), reverse=True)
    elif sort == "due_date":
        rows.sort(key=lambda r: (r["due_date"] is None, r["due_date"] or date.max, r["id"]))
    elif sort == "amount_high":
        rows.sort(key=lambda r: (r["net_billed"], r["id"]), reverse=True)
    else:
        rows.sort(key=lambda r: (r["invoice_date"], r["id"]), reverse=True)
    return rows


def credit_status(limit_amount, exposure):
    if limit_amount is None:
        return {"limit_amount": None, "exposure": fmt(exposure), "available": None,
                "utilization_pct": None, "status": "no_limit", "warning": ""}
    limit_val = q2(limit_amount)
    exp = q2(exposure)
    available = limit_val - exp
    util = pct(exp, limit_val) if limit_val > ZERO else (HUNDRED if exp > ZERO else ZERO)
    if exp > limit_val:
        state, warning = "exceeded", f"Credit limit exceeded by ₹{exp - limit_val:,.2f}."
    elif limit_val > ZERO and exp == limit_val:
        state, warning = "at_limit", "Credit limit reached."
    elif limit_val > ZERO and util >= Decimal("80.00"):
        state, warning = "approaching", f"Approaching credit limit ({util:.0f}% used)."
    else:
        state, warning = "within_limit", ""
    return {
        "limit_amount": fmt(limit_val),
        "exposure": fmt(exp),
        "available": fmt(max(ZERO, available)),
        "over_by": fmt(max(ZERO, exp - limit_val)),
        "utilization_pct": fmt(util),
        "status": state,
        "warning": warning,
    }


def _summarize_group(invoices, limit_obj=None):
    original = sum((r["original_amount"] for r in invoices), ZERO)
    adjustments = sum((r["billing_adjustments"] for r in invoices), ZERO)
    credit_notes = sum((r["credit_notes"] for r in invoices), ZERO)
    debit_adjustments = sum((r["debit_adjustments"] for r in invoices), ZERO)
    net_billed = sum((r["net_billed"] for r in invoices), ZERO)
    gross_paid = sum((r["gross_paid"] for r in invoices), ZERO)
    reversals = sum((r["payment_reversals"] for r in invoices), ZERO)
    valid_paid = sum((r["paid"] for r in invoices), ZERO)
    written_off = sum((r["written_off"] for r in invoices), ZERO)
    recoveries = sum((r["write_off_recoveries"] for r in invoices), ZERO)
    outstanding = sum((r["outstanding"] for r in invoices), ZERO)
    overdue = sum((r["outstanding"] for r in invoices if r["is_overdue"]), ZERO)
    no_due_amount = sum((r["outstanding"] for r in invoices if r["outstanding"] > ZERO and r["due_date"] is None), ZERO)
    unallocated = sum((r["unallocated_credit"] for r in invoices), ZERO)

    unpaid_count = sum(1 for r in invoices if r["status"] == "Unpaid")
    partial_count = sum(1 for r in invoices if r["status"] == "Partially paid")
    paid_count = sum(1 for r in invoices if r["status"] == "Paid")
    written_off_count = sum(1 for r in invoices if r["status"] == "Written off")
    overdue_count = sum(1 for r in invoices if r["is_overdue"])

    payment_dates = [r["last_payment_date"] for r in invoices if r["last_payment_date"]]
    last_payment_date = max(payment_dates) if payment_dates else None

    open_invoices = [r for r in invoices if r["outstanding"] > ZERO]
    open_invoices.sort(key=lambda r: (r["invoice_date"], r["id"]))
    oldest_open = open_invoices[0] if open_invoices else None

    overdue_invoices = [r for r in invoices if r["is_overdue"]]
    overdue_invoices.sort(key=lambda r: (r["due_date"], r["id"]))
    oldest_overdue = overdue_invoices[0] if overdue_invoices else None

    limit_amount = limit_obj.limit_amount if limit_obj else None
    credit = credit_status(limit_amount, outstanding)

    return {
        "original_charges": original,
        "credit_notes": credit_notes,
        "debit_adjustments": debit_adjustments,
        "billing_adjustments": adjustments,
        "net_billed": net_billed,
        "gross_payments": gross_paid,
        "reversals": reversals,
        "valid_payments": valid_paid,
        "written_off": written_off,
        "write_off_recoveries": recoveries,
        "outstanding": outstanding,
        "overdue": overdue,
        "no_due_date_amount": no_due_amount,
        "unallocated_credit": unallocated,
        "invoice_count": len(invoices),
        "unpaid_count": unpaid_count,
        "partial_count": partial_count,
        "paid_count": paid_count,
        "written_off_count": written_off_count,
        "overdue_count": overdue_count,
        "collection_pct": pct(valid_paid, net_billed),
        "last_payment_date": last_payment_date,
        "oldest_outstanding": oldest_open,
        "oldest_overdue": oldest_overdue,
        "credit": credit,
    }


def serialize_summary(s):
    oldest = s["oldest_outstanding"]
    oldest_od = s["oldest_overdue"]
    return {
        "original_charges": fmt(s["original_charges"]),
        "credit_notes": fmt(s["credit_notes"]),
        "debit_adjustments": fmt(s["debit_adjustments"]),
        "billing_adjustments": fmt(s["billing_adjustments"]),
        "net_billed": fmt(s["net_billed"]),
        "gross_payments": fmt(s["gross_payments"]),
        "reversals": fmt(s["reversals"]),
        "valid_payments": fmt(s["valid_payments"]),
        "written_off": fmt(s["written_off"]),
        "write_off_recoveries": fmt(s["write_off_recoveries"]),
        "outstanding": fmt(s["outstanding"]),
        "overdue": fmt(s["overdue"]),
        "no_due_date_amount": fmt(s["no_due_date_amount"]),
        "unallocated_credit": fmt(s["unallocated_credit"]),
        "invoice_count": s["invoice_count"],
        "unpaid_count": s["unpaid_count"],
        "partial_count": s["partial_count"],
        "paid_count": s["paid_count"],
        "written_off_count": s["written_off_count"],
        "overdue_count": s["overdue_count"],
        "collection_pct": fmt(s["collection_pct"]),
        "last_payment_date": s["last_payment_date"].isoformat() if s["last_payment_date"] else None,
        "oldest_outstanding": {
            "id": oldest["id"],
            "invoice_number": oldest["invoice_number"],
            "invoice_date": oldest["invoice_date"].isoformat(),
            "due_date": oldest["due_date"].isoformat() if oldest["due_date"] else None,
            "outstanding": fmt(oldest["outstanding"]),
            "days_overdue": oldest["days_overdue"],
        } if oldest else None,
        "oldest_overdue": {
            "id": oldest_od["id"],
            "invoice_number": oldest_od["invoice_number"],
            "due_date": oldest_od["due_date"].isoformat() if oldest_od["due_date"] else None,
            "outstanding": fmt(oldest_od["outstanding"]),
            "days_overdue": oldest_od["days_overdue"],
        } if oldest_od else None,
        "credit": s["credit"],
    }


def farmer_summary(farmer, today=None):
    invoices = get_invoices(farmer=farmer, today=today)
    limit_obj = FarmerCreditLimit.objects.filter(farmer=farmer).first()
    summary = _summarize_group(invoices, limit_obj)
    return summary, invoices


def farmer_deposits(farmer):
    """Refundable tool security deposits — kept strictly separate from ordinary receivables."""
    loans = Loan.objects.filter(request__farmer=farmer).select_related("machine__resource", "request").order_by("issued", "pk")
    rows = []
    held_total = ZERO
    refunded_total = ZERO
    damage_total = ZERO
    for loan in loans:
        deposit = q2(loan.deposit)
        damage = q2(loan.damage) if loan.damage is not None else ZERO
        refund = q2(loan.refund) if loan.refund is not None else None
        if loan.returned is None:
            held_total += deposit
            status = "Held"
        else:
            damage_total += damage
            refunded_total += refund or ZERO
            status = "Settled"
        rows.append({
            "id": loan.pk,
            "reference": f"LOAN-{loan.pk:06d}",
            "tool": loan.machine.resource.code,
            "issued": loan.issued.isoformat(),
            "due": loan.due.isoformat(),
            "returned": loan.returned.isoformat() if loan.returned else None,
            "deposit": fmt(deposit),
            "damage": fmt(damage),
            "refund": fmt(refund) if refund is not None else None,
            "status": status,
        })
    return {
        "rows": rows,
        "held_total": fmt(held_total),
        "refunded_total": fmt(refunded_total),
        "damage_applied": fmt(damage_total),
    }


def _actor_label(user):
    if not user:
        return "System"
    name = (user.get_full_name() or "").strip()
    return name or user.username


def farmer_ledger(farmer, *, start=None, end=None, today=None, include_internal=True):
    """Build the authoritative Digital Khata chronological ledger for a farmer.

    Opening balance includes all transactions strictly before `start`.
    Running balance is never reset to zero when filtering by date.
    Refundable security deposits are returned separately so they never distort receivables.
    """
    ref_day = today or timezone.localdate()
    invoices = get_invoices(farmer=farmer, today=ref_day)

    entries = []
    for inv in invoices:
        entries.append({
            "at": inv["created_at"],
            "effective_date": inv["invoice_date"],
            "sort_order": 0,
            "reference": inv["invoice_number"],
            "txn_type": CHARGE_KIND_LABELS.get(inv["kind"], "Invoice"),
            "txn_code": inv["kind"],
            "description": f"{inv['service']} ({inv['quantity']:g} {inv['unit']} @ ₹{inv['rate']:.2f})",
            "invoice_id": inv["id"],
            "invoice_number": inv["invoice_number"],
            "receipt_id": None,
            "receipt_number": None,
            "debit": inv["original_amount"],
            "credit": ZERO,
            "recorded_by": "System",
            "audit_ref": f"charge:{inv['id']}",
            "affects_balance": True,
        })
        for r in inv["receipts"]:
            method_label = {"cash": "Cash", "upi": "UPI", "razorpay_test": "Razorpay Test"}.get(
                r.method, r.method.title()
            )
            desc = f"{method_label} payment for {inv['invoice_number']}"
            if r.reference:
                desc += f" · Ref: {r.reference}"
            entries.append({
                "at": r.created_at,
                "effective_date": timezone.localdate(r.created_at),
                "sort_order": 1,
                "reference": receipt_number(r.pk),
                "txn_type": f"{method_label} payment",
                "txn_code": f"payment_{r.method}",
                "description": desc,
                "invoice_id": inv["id"],
                "invoice_number": inv["invoice_number"],
                "receipt_id": r.pk,
                "receipt_number": receipt_number(r.pk),
                "debit": ZERO,
                "credit": q2(r.amount),
                "recorded_by": _actor_label(r.actor),
                "audit_ref": f"receipt:{r.pk}",
                "affects_balance": True,
            })
        for adj in inv["adjustments"]:
            if adj.state != "approved":
                continue
            amt = q2(adj.amount)
            debit = credit = ZERO
            affects = True
            if adj.kind == "credit_note":
                credit = amt
            elif adj.kind == "debit_adjustment":
                debit = amt
            elif adj.kind == "payment_reversal":
                debit = amt
            elif adj.kind == "write_off":
                credit = amt
            elif adj.kind == "write_off_reversal":
                debit = amt
            elif adj.kind == "write_off_recovery":
                affects = False
            desc = f"{ADJUSTMENT_LABELS.get(adj.kind, adj.kind)} · {inv['invoice_number']}"
            if include_internal and adj.reason:
                desc += f" — {adj.reason}"
            entries.append({
                "at": adj.created_at,
                "effective_date": adj.effective_date,
                "sort_order": 2,
                "reference": adj.reference,
                "txn_type": ADJUSTMENT_LABELS.get(adj.kind, adj.kind),
                "txn_code": adj.kind,
                "description": desc,
                "invoice_id": inv["id"],
                "invoice_number": inv["invoice_number"],
                "receipt_id": adj.receipt_id,
                "receipt_number": receipt_number(adj.receipt_id) if adj.receipt_id else None,
                "debit": debit,
                "credit": credit,
                "recorded_by": _actor_label(adj.approved_by or adj.actor) if include_internal else "Office",
                "audit_ref": f"event:{adj.event_id}" if adj.event_id else f"adjustment:{adj.pk}",
                "affects_balance": affects,
            })

    entries.sort(key=lambda e: (e["effective_date"], e["at"], e["sort_order"], e["reference"]))

    opening = ZERO
    period_entries = []
    running = ZERO
    for e in entries:
        delta = (e["debit"] - e["credit"]) if e["affects_balance"] else ZERO
        if start and e["effective_date"] < start:
            opening += delta
            running = opening
            continue
        if end and e["effective_date"] > end:
            continue
        running += delta
        period_entries.append({
            **e,
            "debit": fmt(e["debit"]),
            "credit": fmt(e["credit"]),
            "running_balance": fmt(running),
            "at": e["at"].isoformat(),
            "effective_date": e["effective_date"].isoformat(),
        })

    period_debits = sum((Decimal(e["debit"]) for e in period_entries if e["affects_balance"]), ZERO)
    period_credits = sum((Decimal(e["credit"]) for e in period_entries if e["affects_balance"]), ZERO)
    period_charges = sum(
        (Decimal(e["debit"]) for e in period_entries if e["txn_code"] in CHARGE_KIND_LABELS),
        ZERO,
    )
    period_payments = sum(
        (Decimal(e["credit"]) for e in period_entries if e["txn_code"].startswith("payment_")),
        ZERO,
    )
    period_write_offs = sum(
        (Decimal(e["credit"]) for e in period_entries if e["txn_code"] == "write_off"),
        ZERO,
    )
    closing = opening + period_debits - period_credits
    summary = _summarize_group(invoices, FarmerCreditLimit.objects.filter(farmer=farmer).first())

    return {
        "farmer": {
            "id": farmer.pk,
            "ref": farmer_ref(farmer.pk),
            "name": farmer.name,
            "phone": farmer.phone,
            "language": farmer.language,
            "village_id": farmer.village_id,
            "village": farmer.village.name,
            "district": farmer.village.district,
            "address": farmer.address,
        },
        "start": start.isoformat() if start else None,
        "end": end.isoformat() if end else None,
        "generated_at": timezone.localtime().isoformat(),
        "opening_balance": fmt(opening),
        "period_charges": fmt(period_charges),
        "period_payments": fmt(period_payments),
        "period_write_offs": fmt(period_write_offs),
        "period_debits": fmt(period_debits),
        "period_credits": fmt(period_credits),
        "closing_balance": fmt(closing),
        "reconciles": closing == summary["outstanding"] if end is None else True,
        "entries": period_entries,
        "deposits": farmer_deposits(farmer),
        "summary": serialize_summary(summary),
    }


def farmer_accounts(params, today=None):
    """Searchable, filterable, sortable farmer-wise receivables listing."""
    ref_day = today or timezone.localdate()
    farmers = list(Farmer.objects.select_related("village").order_by("name", "pk"))
    limits = {l.farmer_id: l for l in FarmerCreditLimit.objects.all()}
    invoices = get_invoices(today=ref_day)
    by_farmer = defaultdict(list)
    for inv in invoices:
        if inv["farmer_id"]:
            by_farmer[inv["farmer_id"]].append(inv)

    rows = []
    for farmer in farmers:
        s = _summarize_group(by_farmer[farmer.pk], limits.get(farmer.pk))
        rows.append({
            "id": farmer.pk,
            "ref": farmer_ref(farmer.pk),
            "name": farmer.name,
            "phone": farmer.phone,
            "language": farmer.language,
            "village_id": farmer.village_id,
            "village": farmer.village.name,
            "district": farmer.village.district,
            "original_charges": fmt(s["original_charges"]),
            "net_billed": fmt(s["net_billed"]),
            "paid": fmt(s["valid_payments"]),
            "written_off": fmt(s["written_off"]),
            "outstanding": fmt(s["outstanding"]),
            "overdue": fmt(s["overdue"]),
            "overdue_count": s["overdue_count"],
            "unpaid_count": s["unpaid_count"],
            "partial_count": s["partial_count"],
            "credit": s["credit"],
            "last_payment_date": s["last_payment_date"].isoformat() if s["last_payment_date"] else None,
            "oldest_outstanding": (
                {
                    "id": s["oldest_outstanding"]["id"],
                    "invoice_number": s["oldest_outstanding"]["invoice_number"],
                    "due_date": s["oldest_outstanding"]["due_date"].isoformat()
                    if s["oldest_outstanding"]["due_date"]
                    else None,
                    "days_overdue": s["oldest_outstanding"]["days_overdue"],
                }
                if s["oldest_outstanding"]
                else None
            ),
            "_out": s["outstanding"],
            "_od": s["overdue"],
            "_billed": s["net_billed"],
        })

    q = (params.get("q") or "").strip().casefold()
    if q:
        rows = [
            r for r in rows
            if q in f"{r['ref']} {r['name']} {r['village']} {r['phone']}".casefold()
        ]
    village = params.get("village")
    if village and str(village).isdigit():
        vid = int(village)
        rows = [r for r in rows if r["village_id"] == vid]
    status = params.get("status")
    if status == "outstanding":
        rows = [r for r in rows if r["_out"] > ZERO]
    elif status == "overdue":
        rows = [r for r in rows if r["_od"] > ZERO]
    elif status == "clear":
        rows = [r for r in rows if r["_out"] == ZERO]
    elif status == "credit_warning":
        rows = [r for r in rows if r["credit"]["status"] in ("approaching", "at_limit", "exceeded")]

    sort = params.get("sort", "outstanding_desc")
    if sort == "name":
        rows.sort(key=lambda r: (r["name"].casefold(), r["id"]))
    elif sort == "overdue_desc":
        rows.sort(key=lambda r: (r["_od"], r["_out"], r["name"].casefold()), reverse=True)
    elif sort == "billed_desc":
        rows.sort(key=lambda r: (r["_billed"], r["_out"]), reverse=True)
    else:
        rows.sort(key=lambda r: (r["_out"], r["_od"], r["name"].casefold()), reverse=True)

    for r in rows:
        r.pop("_out", None)
        r.pop("_od", None)
        r.pop("_billed", None)
    return rows


def village_dues(params=None, today=None):
    """Village-wise receivable aggregation reconciled against farmer & invoice totals."""
    params = params or {}
    ref_day = today or timezone.localdate()
    villages = list(Village.objects.order_by("name", "pk"))
    farmer_counts = dict(
        Farmer.objects.values("village_id").annotate(c=Count("pk")).values_list("village_id", "c")
    )
    invoices = get_invoices(today=ref_day)
    if params.get("from"):
        start = date.fromisoformat(params["from"])
        invoices = [r for r in invoices if r["invoice_date"] >= start]
    if params.get("to"):
        end = date.fromisoformat(params["to"])
        invoices = [r for r in invoices if r["invoice_date"] <= end]

    by_village = defaultdict(list)
    for inv in invoices:
        if inv["village_id"]:
            by_village[inv["village_id"]].append(inv)

    rows = []
    for v in villages:
        v_invs = by_village[v.pk]
        s = _summarize_group(v_invs)
        farmers_with_dues = {r["farmer_id"] for r in v_invs if r["outstanding"] > ZERO and r["farmer_id"]}
        oldest = s["oldest_outstanding"]
        rows.append({
            "id": v.pk,
            "name": v.name,
            "district": v.district,
            "registered_farmers": farmer_counts.get(v.pk, 0),
            "farmers_with_dues": len(farmers_with_dues),
            "original_charges": fmt(s["original_charges"]),
            "net_billed": fmt(s["net_billed"]),
            "paid": fmt(s["valid_payments"]),
            "written_off": fmt(s["written_off"]),
            "outstanding": fmt(s["outstanding"]),
            "overdue": fmt(s["overdue"]),
            "collection_pct": fmt(s["collection_pct"]),
            "oldest_outstanding": (
                {
                    "id": oldest["id"],
                    "invoice_number": oldest["invoice_number"],
                    "invoice_date": oldest["invoice_date"].isoformat(),
                    "due_date": oldest["due_date"].isoformat() if oldest["due_date"] else None,
                    "days_overdue": oldest["days_overdue"],
                }
                if oldest
                else None
            ),
            "_out": s["outstanding"],
        })

    q = (params.get("q") or "").strip().casefold()
    if q:
        rows = [r for r in rows if q in f"{r['name']} {r['district']}".casefold()]
    rows.sort(key=lambda r: (r["_out"], r["name"].casefold()), reverse=True)
    total_outstanding = sum((r["_out"] for r in rows), ZERO)
    for r in rows:
        r.pop("_out", None)
    return {
        "villages": rows,
        "total_outstanding": fmt(total_outstanding),
        "total_overdue": fmt(sum((Decimal(r["overdue"]) for r in rows), ZERO)),
        "total_billed": fmt(sum((Decimal(r["net_billed"]) for r in rows), ZERO)),
        "total_collected": fmt(sum((Decimal(r["paid"]) for r in rows), ZERO)),
        "total_written_off": fmt(sum((Decimal(r["written_off"]) for r in rows), ZERO)),
    }


def ageing_report(*, group_by="farmer", as_of_day=None, params=None):
    """Receivables ageing report based on invoice due dates and remaining outstanding balances."""
    params = params or {}
    ref_day = as_of_day or timezone.localdate()
    invoices = get_invoices(as_of_day=as_of_day, today=ref_day)
    if params.get("village") and str(params["village"]).isdigit():
        vid = int(params["village"])
        invoices = [r for r in invoices if r["village_id"] == vid]
    if params.get("farmer") and str(params["farmer"]).isdigit():
        fid = int(params["farmer"])
        invoices = [r for r in invoices if r["farmer_id"] == fid]

    open_invs = [r for r in invoices if r["outstanding"] > ZERO]
    totals = empty_buckets()
    rows = []

    if group_by == "invoice":
        for inv in sorted(open_invs, key=lambda r: (r["days_overdue"], r["outstanding"]), reverse=True):
            b = empty_buckets()
            if inv["ageing_bucket"]:
                b[inv["ageing_bucket"]] = inv["outstanding"]
                totals[inv["ageing_bucket"]] += inv["outstanding"]
            od = inv["outstanding"] if inv["is_overdue"] else ZERO
            rows.append({
                "key": inv["id"],
                "label": inv["invoice_number"],
                "sublabel": f"{inv['farmer_name']} · {inv['village_name']}",
                "due_date": inv["due_date"].isoformat() if inv["due_date"] else None,
                "days_overdue": inv["days_overdue"],
                "buckets": {k: fmt(v) for k, v in b.items()},
                "outstanding": fmt(inv["outstanding"]),
                "overdue": fmt(od),
                "overdue_pct": fmt(pct(od, inv["outstanding"])),
            })
    elif group_by == "village":
        grouped = defaultdict(list)
        for inv in open_invs:
            grouped[(inv["village_id"], inv["village_name"])].append(inv)
        for (vid, vname), items in sorted(grouped.items(), key=lambda kv: sum((i["outstanding"] for i in kv[1]), ZERO), reverse=True):
            b = empty_buckets()
            for inv in items:
                if inv["ageing_bucket"]:
                    b[inv["ageing_bucket"]] += inv["outstanding"]
                    totals[inv["ageing_bucket"]] += inv["outstanding"]
            out = sum((i["outstanding"] for i in items), ZERO)
            od = sum((i["outstanding"] for i in items if i["is_overdue"]), ZERO)
            rows.append({
                "key": vid,
                "label": vname,
                "sublabel": f"{len({i['farmer_id'] for i in items})} farmers",
                "buckets": {k: fmt(v) for k, v in b.items()},
                "outstanding": fmt(out),
                "overdue": fmt(od),
                "overdue_pct": fmt(pct(od, out)),
            })
    else:
        grouped = defaultdict(list)
        for inv in open_invs:
            grouped[(inv["farmer_id"], inv["farmer_name"], inv["village_name"])].append(inv)
        for (fid, fname, vname), items in sorted(grouped.items(), key=lambda kv: sum((i["outstanding"] for i in kv[1]), ZERO), reverse=True):
            b = empty_buckets()
            for inv in items:
                if inv["ageing_bucket"]:
                    b[inv["ageing_bucket"]] += inv["outstanding"]
                    totals[inv["ageing_bucket"]] += inv["outstanding"]
            out = sum((i["outstanding"] for i in items), ZERO)
            od = sum((i["outstanding"] for i in items if i["is_overdue"]), ZERO)
            rows.append({
                "key": fid,
                "label": fname,
                "sublabel": vname,
                "buckets": {k: fmt(v) for k, v in b.items()},
                "outstanding": fmt(out),
                "overdue": fmt(od),
                "overdue_pct": fmt(pct(od, out)),
            })

    total_out = sum(totals.values(), ZERO)
    total_od = totals["d1_30"] + totals["d31_60"] + totals["d61_90"] + totals["d90_plus"]
    return {
        "as_of": ref_day.isoformat(),
        "group_by": group_by,
        "bucket_meta": [{"key": k, "label": label} for k, label in AGEING_BUCKETS],
        "rows": rows,
        "totals": {k: fmt(v) for k, v in totals.items()},
        "total_outstanding": fmt(total_out),
        "total_overdue": fmt(total_od),
        "overdue_pct": fmt(pct(total_od, total_out)),
        "reconciles": total_out == sum((r["outstanding"] for r in open_invs), ZERO),
    }


def receivables_overview(today=None):
    """Aggregate KPI dashboard for the ERP Finance Receivables Overview screen."""
    ref_day = today or timezone.localdate()
    invoices = get_invoices(today=ref_day)
    summary = _summarize_group(invoices)
    farmers_with_dues = {r["farmer_id"] for r in invoices if r["outstanding"] > ZERO and r["farmer_id"]}
    farmers_overdue = {r["farmer_id"] for r in invoices if r["is_overdue"] and r["farmer_id"]}
    ageing = ageing_report(group_by="farmer", params={}, as_of_day=None)
    villages = village_dues(today=ref_day)["villages"][:10]

    recent_receipts = [
        {
            "id": r.pk,
            "reference": receipt_number(r.pk),
            "charge_id": r.charge_id,
            "invoice_number": invoice_number(r.charge_id),
            "farmer_id": charge_farmer(r.charge).pk if charge_farmer(r.charge) else None,
            "farmer_name": charge_farmer(r.charge).name if charge_farmer(r.charge) else "Unknown",
            "method": r.method,
            "amount": fmt(r.amount),
            "created_at": r.created_at.isoformat(),
            "recorded_by": _actor_label(r.actor),
        }
        for r in Receipt.objects.select_related(
            "charge__request__farmer", "charge__job__request__farmer", "actor"
        ).order_by("-created_at", "-pk")[:8]
    ]

    recent_reminders = [
        {
            "id": log.pk,
            "farmer_id": log.farmer_id,
            "farmer_name": log.farmer.name,
            "invoice_number": invoice_number(log.charge_id) if log.charge_id else "Consolidated",
            "outstanding_amount": fmt(log.outstanding_amount),
            "language": log.language,
            "status": log.status,
            "source": log.source,
            "created_at": log.created_at.isoformat(),
        }
        for log in ReminderLog.objects.select_related("farmer").order_by("-created_at", "-pk")[:8]
    ]

    followup = [
        {
            "id": r["key"],
            "name": r["label"],
            "village": r["sublabel"],
            "outstanding": r["outstanding"],
            "overdue": r["overdue"],
        }
        for r in ageing["rows"][:8]
        if Decimal(r["overdue"]) > ZERO
    ]

    return {
        "as_of": ref_day.isoformat(),
        "kpis": {
            "total_outstanding": fmt(summary["outstanding"]),
            "total_overdue": fmt(summary["overdue"]),
            "total_collected": fmt(summary["valid_payments"]),
            "total_billed": fmt(summary["net_billed"]),
            "total_written_off": fmt(summary["written_off"]),
            "farmers_with_dues": len(farmers_with_dues),
            "farmers_overdue": len(farmers_overdue),
            "unpaid_invoices": summary["unpaid_count"],
            "partially_paid_invoices": summary["partial_count"],
            "overdue_invoices": summary["overdue_count"],
            "no_due_date_invoices": sum(
                1 for r in invoices if r["outstanding"] > ZERO and r["due_date"] is None
            ),
            "collection_pct": fmt(summary["collection_pct"]),
        },
        "oldest_overdue": serialize_summary(summary)["oldest_overdue"],
        "ageing": {
            "buckets": ageing["bucket_meta"],
            "totals": ageing["totals"],
            "total_outstanding": ageing["total_outstanding"],
            "total_overdue": ageing["total_overdue"],
        },
        "villages": villages,
        "recent_collections": recent_receipts,
        "recent_reminders": recent_reminders,
        "followup_farmers": followup,
    }


def invoice_detail(charge_id, today=None):
    """Full invoice detail payload including payment history, term history, adjustments, reminders."""
    ref_day = today or timezone.localdate()
    invs = [r for r in get_invoices(today=ref_day) if r["id"] == charge_id]
    if not invs:
        return None
    inv = invs[0]
    term_history = [
        {
            "id": h.pk,
            "previous_due": h.previous_due.isoformat() if h.previous_due else None,
            "new_due": h.new_due.isoformat() if h.new_due else None,
            "term_type": h.term_type,
            "reason": h.reason,
            "actor": _actor_label(h.actor),
            "created_at": h.created_at.isoformat(),
        }
        for h in CreditTermHistory.objects.filter(request_id=inv["request_id"])
        .select_related("actor")
        .order_by("-created_at", "-pk")
    ] if inv["request_id"] else []

    reminders = [
        {
            "id": log.pk,
            "outstanding_amount": fmt(log.outstanding_amount),
            "language": log.language,
            "reminder_type": log.reminder_type,
            "source": log.source,
            "status": log.status,
            "failure_reason": log.failure_reason,
            "provider_ref": log.provider_ref,
            "created_at": log.created_at.isoformat(),
            "sent_at": log.sent_at.isoformat() if log.sent_at else None,
            "initiating_user": _actor_label(log.initiating_user),
        }
        for log in ReminderLog.objects.filter(Q(charge_id=charge_id) | Q(farmer_id=inv["farmer_id"], charge__isnull=True))
        .select_related("initiating_user")
        .order_by("-created_at", "-pk")[:50]
    ]

    return {
        **serialize_invoice(inv),
        "receipts": [
            {
                "id": r.pk,
                "reference": receipt_number(r.pk),
                "method": r.method,
                "provider_reference": r.reference or "",
                "amount": fmt(r.amount),
                "created_at": r.created_at.isoformat(),
                "recorded_by": _actor_label(r.actor),
                "reversed": r.pk in inv["reversed_receipt_ids"],
            }
            for r in inv["receipts"]
        ],
        "adjustments": [
            {
                "id": a.pk,
                "reference": a.reference,
                "kind": a.kind,
                "kind_label": ADJUSTMENT_LABELS.get(a.kind, a.kind),
                "amount": fmt(a.amount),
                "effective_date": a.effective_date.isoformat(),
                "reason": a.reason,
                "notes": a.notes,
                "state": a.state,
                "actor": _actor_label(a.actor),
                "approved_by": _actor_label(a.approved_by) if a.approved_by else None,
                "approved_at": a.approved_at.isoformat() if a.approved_at else None,
                "event_id": a.event_id,
                "created_at": a.created_at.isoformat(),
            }
            for a in inv["adjustments"]
        ],
        "term_history": term_history,
        "reminders": reminders,
        "audit_trail": [
            {
                "id": ev.pk,
                "action": ev.action,
                "actor": _actor_label(ev.actor),
                "status": ev.result.get("status", ""),
                "created_at": ev.created_at.isoformat(),
            }
            for ev in Event.objects.filter(
                subject__in=[f"charge:{charge_id}", f"request:{inv['request_id']}"]
            )
            .select_related("actor")
            .order_by("-created_at", "-pk")[:30]
        ],
    }


def get_reminder_policy():
    policy, _ = ReminderPolicy.objects.get_or_create(
        pk=1,
        defaults={
            "label": "default",
            "enabled": False,
            "default_payment_days": None,
            "days_before_due": 3,
            "remind_on_due": True,
            "days_after_due": 1,
            "overdue_interval_days": 7,
            "min_interval_hours": 24,
            "max_attempts_per_invoice": 5,
            "eligible_statuses": ["Unpaid", "Partially paid"],
            "preferred_language": "auto",
        },
    )
    return policy


def credit_management_overview(today=None):
    ref_day = today or timezone.localdate()
    accounts = farmer_accounts({"sort": "outstanding_desc"}, today=ref_day)
    history = [
        {
            "id": h.pk,
            "farmer_id": h.farmer_id,
            "farmer_name": h.farmer.name,
            "previous_limit": fmt(h.previous_limit) if h.previous_limit is not None else None,
            "new_limit": fmt(h.new_limit) if h.new_limit is not None else None,
            "reason": h.reason,
            "override_note": h.override_note,
            "actor": _actor_label(h.actor),
            "created_at": h.created_at.isoformat(),
        }
        for h in CreditLimitHistory.objects.select_related("farmer", "actor").order_by("-created_at", "-pk")[:50]
    ]
    return {"farmers": accounts, "history": history}


def write_offs_overview():
    rows = [
        {
            "id": a.pk,
            "reference": a.reference,
            "charge_id": a.charge_id,
            "invoice_number": invoice_number(a.charge_id),
            "farmer_id": charge_farmer(a.charge).pk if charge_farmer(a.charge) else None,
            "farmer_name": charge_farmer(a.charge).name if charge_farmer(a.charge) else "Unknown",
            "village_name": a.charge.village.name if a.charge.village_id else "",
            "kind": a.kind,
            "kind_label": ADJUSTMENT_LABELS.get(a.kind, a.kind),
            "amount": fmt(a.amount),
            "effective_date": a.effective_date.isoformat(),
            "reason": a.reason,
            "notes": a.notes,
            "state": a.state,
            "actor": _actor_label(a.actor),
            "approved_by": _actor_label(a.approved_by) if a.approved_by else None,
            "approved_at": a.approved_at.isoformat() if a.approved_at else None,
            "event_id": a.event_id,
            "created_at": a.created_at.isoformat(),
        }
        for a in Adjustment.objects.filter(
            kind__in=("write_off", "write_off_reversal", "write_off_recovery", "credit_note", "payment_reversal", "debit_adjustment")
        )
        .select_related("charge__request__farmer", "charge__job__request__farmer", "charge__village", "actor", "approved_by")
        .order_by("-created_at", "-pk")[:200]
    ]
    return {"items": rows}
