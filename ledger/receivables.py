"""Read balances from allocated receipts and approved adjustments, and record manual collections."""
import re
from decimal import Decimal

from django.db.models import DecimalField, F, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce

from ledger.checkout_posting import ensure_collectible
from ledger.models import Adjustment, Charge, Receipt
from shared.commands import execute
from shared.errors import Problem
from shared.permissions import require_role

ZERO = Decimal("0.00")


def scoped_charges(actor):
    rows = Charge.objects.all()
    if require_role(actor, "FDO") == "F":
        rows = rows.filter(job__operator=actor)
    return rows


def _adj_subquery(kind):
    return (
        Adjustment.objects.filter(charge_id=OuterRef("pk"), kind=kind, state="approved")
        .order_by()
        .values("charge_id")
        .annotate(total=Sum("amount"))
        .values("total")
    )


def balances(rows):
    totals = Receipt.objects.filter(charge_id=OuterRef("pk")).order_by().values("charge_id")
    totals = totals.annotate(total=Sum("amount")).values("total")
    out = DecimalField(max_digits=16, decimal_places=2)
    return rows.annotate(
        gross_paid=Coalesce(Subquery(totals), ZERO, output_field=out),
        credit_notes=Coalesce(Subquery(_adj_subquery("credit_note")), ZERO, output_field=out),
        debit_adjustments=Coalesce(Subquery(_adj_subquery("debit_adjustment")), ZERO, output_field=out),
        payment_reversals=Coalesce(Subquery(_adj_subquery("payment_reversal")), ZERO, output_field=out),
        write_offs=Coalesce(Subquery(_adj_subquery("write_off")), ZERO, output_field=out),
        write_off_reversals=Coalesce(Subquery(_adj_subquery("write_off_reversal")), ZERO, output_field=out),
    ).annotate(
        net_billed=F("amount") + F("debit_adjustments") - F("credit_notes"),
        paid=F("gross_paid") - F("payment_reversals"),
        written_off=F("write_offs") - F("write_off_reversals"),
    ).annotate(
        due=F("net_billed") - F("paid") - F("written_off"),
    )


def record_payment(*, actor_id, charge_id, token, payload):
    if (not isinstance(payload, dict) or not {"amount", "method"} <= payload.keys()
            or payload.keys() - {"amount", "method", "reference"}):
        raise Problem(400, "malformed", "Supply a payment amount and method.")
    value, method = payload["amount"], payload["method"]
    reference = payload.get("reference")
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,14}\.[0-9]{2}", value):
        raise Problem(422, "invalid_amount", "Enter rupees with two decimal places.")
    amount = Decimal(value)
    if amount <= ZERO or method not in ("cash", "upi"):
        raise Problem(422, "invalid_payment", "Choose cash or UPI and enter a positive amount.")
    if "reference" in payload:
        if not isinstance(reference, str) or not reference.isprintable():
            raise Problem(422, "invalid_reference", "Enter a valid payment reference.")
        reference = reference.strip()
        if not 1 <= len(reference) <= 255:
            raise Problem(422, "invalid_reference", "Enter a valid payment reference.")
    if method == "upi" and reference is None:
        raise Problem(422, "invalid_reference", "A UPI reference is required.")

    def apply(actor, charge):
        if require_role(actor, "FDO") == "F" and method != "cash":
            raise Problem(403, "forbidden", "Operators can record cash only.")
        ensure_collectible(charge)
        if reference and Receipt.objects.filter(reference__iexact=reference).exists():
            raise Problem(409, "duplicate_reference", "This payment reference is already recorded.")
        if amount > charge.due:
            raise Problem(422, "invalid_amount", "Amount exceeds the balance due.")
        receipt = Receipt.objects.create(charge=charge, actor=actor, method=method,
                                         amount=amount, reference=reference)
        return receipt.pk, "recorded"

    return execute(actor_id=actor_id, roles="FDO", token=token, action="pay",
                   subject=f"charge:{charge_id}", payload=payload,
                   scope=lambda actor: balances(scoped_charges(actor)).filter(pk=charge_id).first(),
                   apply=apply)
