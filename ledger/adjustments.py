"""Gated commands for credit notes, reversals, write-offs and farmer credit limits."""
import re
from datetime import date
from decimal import Decimal
from uuid import uuid4

from django.utils import timezone

from desk.models import Farmer
from shared.commands import execute
from shared.errors import Problem
from shared.permissions import require_role

from .models import Adjustment, Charge, CreditLimitHistory, FarmerCreditLimit, Receipt
from .receivables import ZERO, balances

REF_PREFIX = {
    "credit_note": "CN",
    "debit_adjustment": "ADJ",
    "payment_reversal": "REV",
    "write_off": "WO",
    "write_off_reversal": "WOR",
    "write_off_recovery": "WRC",
}


def _next_ref(kind):
    prefix = REF_PREFIX[kind]
    return f"{prefix}-{uuid4().hex[:10].upper()}"


def _parse_money(value, label="amount"):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,14}\.[0-9]{2}", value):
        raise Problem(422, "invalid_amount", f"Enter {label} with two decimal places.")
    amt = Decimal(value)
    if amt <= ZERO:
        raise Problem(422, "invalid_amount", f"{label.title()} must be positive.")
    return amt


def _parse_optional_money(value):
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,14}\.[0-9]{2}", value):
        raise Problem(422, "invalid_amount", "Enter credit limit with two decimal places.")
    return Decimal(value)


def _parse_date(value, fallback=None):
    if value is None or value == "":
        return fallback or timezone.localdate()
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value or not 2 <= parsed.year <= 9998:
            raise ValueError
        return parsed
    except (TypeError, ValueError):
        raise Problem(422, "invalid_date", "Enter a valid effective date (YYYY-MM-DD).") from None


def _parse_text(value, field, *, required=False, max_len=255):
    if value is None:
        value = ""
    if not isinstance(value, str) or len(value.strip()) > max_len:
        raise Problem(422, f"invalid_{field}", f"Enter a valid {field} up to {max_len} characters.")
    cleaned = value.strip()
    if required and not cleaned:
        raise Problem(422, f"invalid_{field}", f"{field.replace('_', ' ').title()} is required.")
    return cleaned


def create_adjustment(*, actor_id, charge_id, token, payload):
    """Owner-only credit note, debit adjustment or payment reversal under the write gate."""
    allowed = {"kind", "amount", "reason", "notes", "effective_date", "receipt_id"}
    if not isinstance(payload, dict) or not {"kind", "reason"} <= payload.keys() or payload.keys() - allowed:
        raise Problem(400, "malformed", "Supply kind, amount and reason.")
    kind = payload["kind"]
    if kind not in ("credit_note", "debit_adjustment", "payment_reversal"):
        raise Problem(422, "invalid_kind", "Choose credit_note, debit_adjustment or payment_reversal.")
    reason = _parse_text(payload.get("reason"), "reason", required=True)
    notes = _parse_text(payload.get("notes"), "notes", max_len=1000)
    eff_date = _parse_date(payload.get("effective_date"))
    receipt_id = payload.get("receipt_id")
    amount = None if kind == "payment_reversal" else _parse_money(payload.get("amount"))

    def apply(actor, charge):
        receipt = None
        adj_amount = amount
        if kind == "payment_reversal":
            if type(receipt_id) is not int or receipt_id < 1:
                raise Problem(422, "invalid_receipt", "Select the payment receipt to reverse.")
            receipt = Receipt.objects.filter(pk=receipt_id, charge=charge).first()
            if not receipt:
                raise Problem(404, "not_found", "Receipt not found on this invoice.")
            if Adjustment.objects.filter(receipt=receipt, kind="payment_reversal", state="approved").exists():
                raise Problem(409, "already_closed", "This payment has already been reversed.")
            adj_amount = receipt.amount
        elif kind == "credit_note":
            if adj_amount > charge.due:
                raise Problem(422, "invalid_amount", "Credit note cannot exceed the remaining outstanding balance.")

        adj = Adjustment.objects.create(
            reference=_next_ref(kind),
            charge=charge,
            receipt=receipt,
            kind=kind,
            amount=adj_amount,
            effective_date=eff_date,
            reason=reason,
            notes=notes,
            state="approved",
            actor=actor,
            approved_by=actor,
            approved_at=timezone.now(),
        )
        return adj.pk, "approved"

    res = execute(
        actor_id=actor_id,
        roles="O",
        token=token,
        action=f"ledger_{kind}",
        subject=f"charge:{charge_id}",
        payload=payload,
        scope=lambda _: balances(Charge.objects.all()).filter(pk=charge_id).first(),
        apply=apply,
    )
    Adjustment.objects.filter(pk=res["id"], event_id__isnull=True).update(event_id=res["event"])
    return res


def submit_write_off(*, actor_id, charge_id, token, payload):
    """Request or (for Owner) immediately approve a full or partial bad-debt write-off."""
    allowed = {"amount", "reason", "notes", "effective_date", "approve_now"}
    if not isinstance(payload, dict) or not {"amount", "reason"} <= payload.keys() or payload.keys() - allowed:
        raise Problem(400, "malformed", "Supply write-off amount and mandatory reason.")
    amount = _parse_money(payload["amount"], "write-off amount")
    reason = _parse_text(payload["reason"], "reason", required=True)
    notes = _parse_text(payload.get("notes"), "notes", max_len=1000)
    eff_date = _parse_date(payload.get("effective_date"))
    approve_now = bool(payload.get("approve_now", False))

    def apply(actor, charge):
        role = require_role(actor, "DO")
        if amount > charge.due:
            raise Problem(422, "invalid_amount", "Write-off exceeds the remaining eligible outstanding amount.")
        state = "approved" if (approve_now and role == "O") else "pending"
        if approve_now and role != "O":
            raise Problem(403, "forbidden", "Only the Owner can approve bad-debt write-offs.")
        adj = Adjustment.objects.create(
            reference=_next_ref("write_off"),
            charge=charge,
            kind="write_off",
            amount=amount,
            effective_date=eff_date,
            reason=reason,
            notes=notes,
            state=state,
            actor=actor,
            approved_by=actor if state == "approved" else None,
            approved_at=timezone.now() if state == "approved" else None,
        )
        return adj.pk, state

    res = execute(
        actor_id=actor_id,
        roles="DO",
        token=token,
        action="write_off_request",
        subject=f"charge:{charge_id}",
        payload=payload,
        scope=lambda _: balances(Charge.objects.all()).filter(pk=charge_id).first(),
        apply=apply,
    )
    Adjustment.objects.filter(pk=res["id"], event_id__isnull=True).update(event_id=res["event"])
    return res


def decide_write_off(*, actor_id, adjustment_id, decision, token, payload):
    """Owner-only approval or rejection of a pending write-off."""
    if decision not in ("approve", "reject"):
        raise Problem(400, "malformed", "Invalid write-off decision.")
    if not isinstance(payload, dict) or payload.keys() - {"notes"}:
        raise Problem(400, "malformed", "Unexpected fields.")
    notes = _parse_text(payload.get("notes"), "notes", max_len=1000)

    def apply(actor, adj):
        if adj.kind != "write_off" or adj.state != "pending":
            raise Problem(409, "already_closed", "This write-off is not pending approval.")
        if decision == "approve":
            charge = balances(Charge.objects.filter(pk=adj.charge_id)).first()
            if adj.amount > charge.due:
                raise Problem(
                    422,
                    "invalid_amount",
                    "Remaining balance changed. Write-off now exceeds eligible outstanding amount.",
                )
            adj.state = "approved"
            adj.approved_by = actor
            adj.approved_at = timezone.now()
            if notes:
                adj.notes = (adj.notes + "\n" + notes).strip()
            adj.save(update_fields=["state", "approved_by", "approved_at", "notes"])
            return adj.pk, "approved"
        adj.state = "rejected"
        adj.approved_by = actor
        adj.approved_at = timezone.now()
        if notes:
            adj.notes = (adj.notes + "\n" + notes).strip()
        adj.save(update_fields=["state", "approved_by", "approved_at", "notes"])
        return adj.pk, "rejected"

    return execute(
        actor_id=actor_id,
        roles="O",
        token=token,
        action=f"write_off_{decision}",
        subject=f"adjustment:{adjustment_id}",
        payload=payload,
        scope=lambda _: Adjustment.objects.filter(pk=adjustment_id).first(),
        apply=apply,
    )


def reverse_write_off(*, actor_id, adjustment_id, token, payload):
    """Owner-only reversal of an approved write-off, preserving complete history."""
    if not isinstance(payload, dict) or "reason" not in payload or payload.keys() - {"reason", "notes", "effective_date"}:
        raise Problem(400, "malformed", "Supply a mandatory reversal reason.")
    reason = _parse_text(payload["reason"], "reason", required=True)
    notes = _parse_text(payload.get("notes"), "notes", max_len=1000)
    eff_date = _parse_date(payload.get("effective_date"))

    def apply(actor, adj):
        if adj.kind != "write_off" or adj.state != "approved":
            raise Problem(409, "already_closed", "Only an approved write-off can be reversed.")
        if Adjustment.objects.filter(related_adjustment=adj, kind="write_off_reversal", state="approved").exists():
            raise Problem(409, "already_closed", "This write-off has already been reversed.")
        rev = Adjustment.objects.create(
            reference=_next_ref("write_off_reversal"),
            charge_id=adj.charge_id,
            related_adjustment=adj,
            kind="write_off_reversal",
            amount=adj.amount,
            effective_date=eff_date,
            reason=reason,
            notes=notes,
            state="approved",
            actor=actor,
            approved_by=actor,
            approved_at=timezone.now(),
        )
        adj.state = "reversed"
        adj.save(update_fields=["state"])
        return rev.pk, "reversed"

    res = execute(
        actor_id=actor_id,
        roles="O",
        token=token,
        action="write_off_reverse",
        subject=f"adjustment:{adjustment_id}",
        payload=payload,
        scope=lambda _: Adjustment.objects.filter(pk=adjustment_id).first(),
        apply=apply,
    )
    Adjustment.objects.filter(pk=res["id"], event_id__isnull=True).update(event_id=res["event"])
    return res


def recover_write_off(*, actor_id, adjustment_id, token, payload):
    """Owner-only recovery of a previously written-off amount.

    Creates a write_off_reversal for the recovered portion plus a Receipt
    for the actual cash/UPI payment received so collected cash and historical
    write-offs both reconcile accurately.
    """
    allowed = {"amount", "method", "reference", "reason", "notes", "effective_date"}
    if not isinstance(payload, dict) or not {"amount", "method", "reason"} <= payload.keys() or payload.keys() - allowed:
        raise Problem(400, "malformed", "Supply recovery amount, payment method and reason.")
    amount = _parse_money(payload["amount"], "recovery amount")
    method = payload["method"]
    if method not in ("cash", "upi"):
        raise Problem(422, "invalid_payment", "Choose cash or UPI.")
    pay_ref = _parse_text(payload.get("reference"), "reference") or None
    if method == "upi" and not pay_ref:
        raise Problem(422, "invalid_reference", "A UPI reference is required.")
    reason = _parse_text(payload["reason"], "reason", required=True)
    notes = _parse_text(payload.get("notes"), "notes", max_len=1000)
    eff_date = _parse_date(payload.get("effective_date"))

    def apply(actor, adj):
        if adj.kind != "write_off" or adj.state != "approved":
            raise Problem(409, "already_closed", "Only an active approved write-off can be recovered.")
        recovered_so_far = sum(
            (a.amount for a in Adjustment.objects.filter(related_adjustment=adj, kind="write_off_recovery", state="approved")),
            ZERO,
        )
        remaining = adj.amount - recovered_so_far
        if amount > remaining:
            raise Problem(422, "invalid_amount", "Recovery exceeds the remaining written-off amount.")
        if pay_ref and Receipt.objects.filter(reference__iexact=pay_ref).exists():
            raise Problem(409, "duplicate_reference", "This payment reference is already recorded.")
        Adjustment.objects.create(
            reference=_next_ref("write_off_reversal"),
            charge_id=adj.charge_id,
            related_adjustment=adj,
            kind="write_off_reversal",
            amount=amount,
            effective_date=eff_date,
            reason=f"Restored for recovery: {reason}"[:255],
            notes=notes,
            state="approved",
            actor=actor,
            approved_by=actor,
            approved_at=timezone.now(),
        )
        Receipt.objects.create(
            charge_id=adj.charge_id,
            actor=actor,
            method=method,
            amount=amount,
            reference=pay_ref,
        )
        rec = Adjustment.objects.create(
            reference=_next_ref("write_off_recovery"),
            charge_id=adj.charge_id,
            related_adjustment=adj,
            kind="write_off_recovery",
            amount=amount,
            effective_date=eff_date,
            reason=reason,
            notes=notes,
            state="approved",
            actor=actor,
            approved_by=actor,
            approved_at=timezone.now(),
        )
        return rec.pk, "recovered"

    res = execute(
        actor_id=actor_id,
        roles="O",
        token=token,
        action="write_off_recover",
        subject=f"adjustment:{adjustment_id}",
        payload=payload,
        scope=lambda _: Adjustment.objects.filter(pk=adjustment_id).first(),
        apply=apply,
    )
    Adjustment.objects.filter(pk=res["id"], event_id__isnull=True).update(event_id=res["event"])
    return res


def update_credit_limit(*, actor_id, farmer_id, token, payload):
    """Owner-only update of a farmer's optional credit limit with mandatory reason and history."""
    allowed = {"limit_amount", "reason", "override_note"}
    if not isinstance(payload, dict) or "reason" not in payload or payload.keys() - allowed:
        raise Problem(400, "malformed", "Supply credit limit amount (or null) and mandatory reason.")
    limit_amount = _parse_optional_money(payload.get("limit_amount"))
    reason = _parse_text(payload["reason"], "reason", required=True)
    override_note = _parse_text(payload.get("override_note"), "override_note")

    def apply(actor, farmer):
        existing = FarmerCreditLimit.objects.filter(farmer=farmer).first()
        previous = existing.limit_amount if existing else None
        if existing:
            existing.limit_amount = limit_amount
            existing.reason = reason
            existing.updated_by = actor
            existing.version += 1
            existing.save(update_fields=["limit_amount", "reason", "updated_by", "updated_at", "version"])
            limit_obj = existing
        else:
            limit_obj = FarmerCreditLimit.objects.create(
                farmer=farmer,
                limit_amount=limit_amount,
                reason=reason,
                updated_by=actor,
            )
        hist = CreditLimitHistory.objects.create(
            farmer=farmer,
            previous_limit=previous,
            new_limit=limit_amount,
            reason=reason,
            override_note=override_note,
            actor=actor,
        )
        return limit_obj.pk, f"updated:{hist.pk}"

    res = execute(
        actor_id=actor_id,
        roles="O",
        token=token,
        action="credit_limit_update",
        subject=f"farmer:{farmer_id}",
        payload=payload,
        scope=lambda _: Farmer.objects.filter(pk=farmer_id).first(),
        apply=apply,
    )
    if res["status"].startswith("updated:"):
        hist_id = int(res["status"].split(":", 1)[1])
        CreditLimitHistory.objects.filter(pk=hist_id, event_id__isnull=True).update(event_id=res["event"])
        res["status"] = "updated"
    return res
