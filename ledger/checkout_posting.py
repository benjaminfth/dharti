"""Local checkout operations for B21 to call around the provider boundary."""
from django.db.models import Sum

from shared.commands import execute
from shared.errors import Problem

from .checkout import Capture
from .models import BLOCKING_ATTEMPT_STATES, Attempt, Receipt


def ensure_collectible(charge):
    """Call under the shared gate before accepting another payment."""
    if Attempt.objects.filter(charge=charge, state__in=BLOCKING_ATTEMPT_STATES).exists():
        raise Problem(409, "payment_review", "Resolve the existing checkout before collecting again.")


def post_capture(*, actor_id, attempt_id, token, capture):
    """Post only server-verified facts, with current charge and attempt checks."""
    if not isinstance(capture, Capture):
        raise TypeError("Expected verified capture facts.")

    def apply(actor, attempt):
        if attempt.order_id != capture.order_id or attempt.amount != capture.amount:
            raise Problem(409, "payment_review", "Capture does not match this attempt.")
        if attempt.state == "posted" and attempt.payment_id == capture.payment_id:
            receipt_id = Receipt.objects.get(charge_id=attempt.charge_id, method="razorpay_test",
                                             reference=capture.payment_id).pk
            return receipt_id, "posted"
        if attempt.state not in ("ready", "review"):
            raise Problem(409, "already_closed", "Checkout is not pending verification.")
        if Receipt.objects.filter(reference=capture.payment_id).exists():
            raise Problem(409, "duplicate_reference", "Payment reference is already recorded.")
        from .receivables import balances
        from .models import Charge
        current = balances(Charge.objects.filter(pk=attempt.charge_id)).first()
        if current is None or capture.amount > current.due:
            raise Problem(409, "payment_review", "Payment exceeds the current outstanding amount.")
        receipt = Receipt.objects.create(charge_id=attempt.charge_id, actor=actor,
                                         method="razorpay_test", amount=capture.amount,
                                         reference=capture.payment_id)
        attempt.state, attempt.payment_id = "posted", capture.payment_id
        attempt.save(update_fields=["state", "payment_id"])
        return receipt.pk, "posted"

    def scope(actor):
        query = Attempt.objects.select_related("charge").filter(pk=attempt_id)
        if actor.groups.filter(name="Farmer").exists():
            query = query.filter(actor=actor, charge__job__request__farmer__user=actor,
                                 charge__job__request__farmer__temporary_password=False)
        return query.first()

    return execute(actor_id=actor_id, roles={"D", "O", "Farmer"}, token=token, action="checkout_capture",
                   subject=f"attempt:{attempt_id}",
                   payload={"order_id": capture.order_id, "payment_id": capture.payment_id,
                            "amount": f"{capture.amount:.2f}"},
                   scope=scope,
                   apply=apply)
