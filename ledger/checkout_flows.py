from decimal import Decimal
from hashlib import sha256
import re
from uuid import UUID, uuid5

from shared.commands import execute
from shared.errors import Problem
from .checkout import RazorpayTest, paise
from .checkout_posting import ensure_collectible, post_capture
from .models import Attempt
from .receivables import balances, scoped_charges


def order(*, actor_id, charge_id, token, payload):
    if (not isinstance(payload, dict) or set(payload) != {"amount"}
            or not isinstance(payload["amount"], str)
            or not re.fullmatch(r"[0-9]{1,14}\.[0-9]{2}", payload["amount"])):
        raise Problem(400, "malformed", "Supply an INR amount.")
    amount = Decimal(payload["amount"])
    paise(amount)
    provider = RazorpayTest()
    claimed = []

    def apply(actor, charge):
        ensure_collectible(charge)
        if amount > charge.due:
            raise Problem(422, "overpayment", "Amount exceeds the outstanding balance.")
        attempt = Attempt.objects.create(actor=actor, charge=charge, amount=amount)
        claimed.append(attempt.pk)
        return attempt.pk, "creating"

    ack = execute(actor_id=actor_id, roles="DO", token=token, action="checkout_order",
                  subject=f"charge:{charge_id}", payload=payload,
                  scope=lambda actor: balances(scoped_charges(actor)).filter(pk=charge_id).first(),
                  apply=apply)
    if not claimed:
        return ack
    order_id = None
    try:
        order_id = provider.create_order(attempt_id=ack["id"], amount=amount)
    except Problem:
        pass

    def result(actor, attempt):
        attempt.state = "ready" if order_id else "review"
        attempt.order_id = order_id
        attempt.save(update_fields=["state", "order_id"])
        return attempt.pk, attempt.state

    return execute(actor_id=actor_id, roles="DO", token=uuid5(UUID(str(token)), "order_result"),
                   action="checkout_order_result", subject=f"attempt:{ack['id']}",
                   payload={"order_id": order_id}, scope=lambda actor: Attempt.objects.filter(
                       pk=ack["id"], actor=actor).first(), apply=result)


def verify(*, actor_id, attempt_id, token, payload):
    fields = {"razorpay_order_id", "razorpay_payment_id", "razorpay_signature"}
    if (not isinstance(payload, dict) or set(payload) != fields
            or any(not isinstance(value, str) or not 1 <= len(value) <= 255
                   for value in payload.values())):
        raise Problem(400, "malformed", "Check the Checkout response.")
    snapshot = []
    canonical = {key: value for key, value in payload.items() if key != "razorpay_signature"}
    canonical["signature_digest"] = sha256(payload["razorpay_signature"].encode()).hexdigest()

    def claim(actor, attempt):
        if attempt.state == "posted":
            if attempt.payment_id != payload["razorpay_payment_id"]:
                raise Problem(409, "already_closed", "Checkout already posted.")
            snapshot.append((attempt.order_id, attempt.amount))
            return attempt.pk, "posted"
        if not attempt.order_id or attempt.state not in ("ready", "review"):
            raise Problem(409, "payment_review", "Reconcile this checkout before continuing.")
        snapshot.append((attempt.order_id, attempt.amount))
        attempt.state = "review"
        attempt.save(update_fields=["state"])
        return attempt.pk, "review"

    ack = execute(actor_id=actor_id, roles="DO", token=token, action="checkout_verify",
                  subject=f"attempt:{attempt_id}", payload=canonical,
                  scope=lambda actor: Attempt.objects.filter(pk=attempt_id, actor=actor).first(),
                  apply=claim)
    if not snapshot:
        attempt = Attempt.objects.filter(pk=attempt_id, actor_id=actor_id).first()
        if not attempt:
            return ack
        if not attempt.order_id:
            raise Problem(409, "payment_review", "Reconcile checkout.")
        snapshot.append((attempt.order_id, attempt.amount))
    capture = RazorpayTest().verify(order_id=snapshot[0][0], amount=snapshot[0][1], payload=payload)
    return post_capture(actor_id=actor_id, attempt_id=attempt_id,
                        token=uuid5(UUID(str(token)), "capture"), capture=capture)
