"""Test-only Razorpay boundary. Verification returns facts, never a receipt."""
import os
import re
from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction
from razorpay import Client
from razorpay.errors import BadRequestError, GatewayError, ServerError, SignatureVerificationError
from requests.exceptions import RequestException

from shared.errors import Problem

OPTIONS = {"timeout": (3, 10), "allow_redirects": False}
API_URL = "https://api.razorpay.com"


@dataclass(frozen=True)
class Capture:
    order_id: str
    payment_id: str
    amount: Decimal


def paise(amount):
    if (not isinstance(amount, Decimal) or not amount.is_finite()
            or not Decimal("1.00") <= amount < Decimal("100000000000000")
            or amount != amount.quantize(Decimal("0.01"))):
        raise Problem(422, "invalid_amount", "Use an INR amount in whole paise, at least ₹1.")
    return int(amount * 100)


def provider_id(value, prefix):
    return isinstance(value, str) and re.fullmatch(prefix + r"_[A-Za-z0-9]{1,80}", value)


def outside_transaction():
    if transaction.get_connection().in_atomic_block:
        raise RuntimeError("Call Razorpay outside the local write transaction.")


class RazorpayTest:
    def __init__(self):
        key = os.environ.get("RAZORPAY_KEY_ID", "")
        secret = os.environ.get("RAZORPAY_KEY_SECRET", "")
        if not re.fullmatch(r"rzp_test_[A-Za-z0-9]+", key) or not secret.strip():
            raise Problem(503, "checkout_unavailable", "Razorpay Test is not configured.")
        self._client = Client(auth=(key, secret), base_url=API_URL)

    @staticmethod
    def _provider_call(call, *args):
        outside_transaction()
        try:
            result = call(*args, **OPTIONS)
        except (BadRequestError, GatewayError, ServerError, RequestException, ValueError):
            raise Problem(409, "payment_review", "Provider outcome requires reconciliation.") from None
        if not isinstance(result, dict):
            raise Problem(409, "payment_review", "Unexpected provider response. Reconcile before retrying.")
        return result

    def create_order(self, *, attempt_id, amount):
        units = paise(amount)
        if type(attempt_id) is not int or not 0 < attempt_id < 2**63:
            raise ValueError("A persisted attempt ID is required.")
        receipt = f"dharti-attempt-{attempt_id}"
        order = self._provider_call(self._client.order.create, {
            "amount": units, "currency": "INR", "receipt": receipt,
        })
        order_id = order.get("id")
        if (not provider_id(order_id, "order") or order.get("currency") != "INR"
                or type(order.get("amount")) is not int or order["amount"] != units
                or order.get("receipt") != receipt or order.get("status") != "created"):
            raise Problem(409, "payment_review", "Unexpected test order. Reconcile before retrying.")
        return order_id

    def verify(self, *, order_id, amount, payload):
        units = paise(amount)
        fields = {"razorpay_order_id", "razorpay_payment_id", "razorpay_signature"}
        if not isinstance(payload, dict) or payload.keys() != fields:
            raise Problem(400, "malformed", "Check the Checkout response fields.")
        payment_id = payload["razorpay_payment_id"]
        signature = payload["razorpay_signature"]
        if (not provider_id(order_id, "order") or payload["razorpay_order_id"] != order_id
                or not provider_id(payment_id, "pay") or not isinstance(signature, str)
                or not re.fullmatch(r"[0-9a-f]{64}", signature)):
            raise Problem(422, "invalid_payment", "The Checkout response does not match this order.")
        try:
            self._client.utility.verify_payment_signature({
                "razorpay_order_id": order_id,
                "razorpay_payment_id": payment_id,
                "razorpay_signature": signature,
            })
        except SignatureVerificationError:
            raise Problem(422, "invalid_signature", "Checkout signature verification failed.") from None
        payment = self._provider_call(self._client.payment.fetch, payment_id)
        if (payment.get("id") != payment_id or payment.get("order_id") != order_id
                or payment.get("currency") != "INR" or type(payment.get("amount")) is not int
                or payment["amount"] != units):
            raise Problem(409, "payment_review", "Payment details differ from the stored order.")
        if (payment.get("status") != "captured" or payment.get("captured") is not True
                or payment.get("amount_refunded") != 0):
            raise Problem(409, "payment_review", "Payment capture must be reconciled before crediting.")
        return Capture(order_id=order_id, payment_id=payment_id, amount=amount)
