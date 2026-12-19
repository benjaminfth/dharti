from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from field.tests.test_b20 import CollectionsTests
from ledger.checkout import Capture
from ledger.models import Attempt, Receipt


class CheckoutFlowTests(CollectionsTests):
    def test_order_verify_and_replay(self):
        self.client.force_login(self.desk)
        headers = {"X-CSRFToken": self.client.cookies["csrftoken"].value,
                   "Idempotency-Key": str(uuid4())}
        url = f"/charges/{self.charge.pk}/order/"
        with patch("ledger.checkout_flows.RazorpayTest") as provider:
            provider.return_value.create_order.return_value = "order_B21Fixture"
            ack = self.client.post(url, {"amount": "500.00"}, content_type="application/json", headers=headers)
            self.assertEqual(ack.status_code, 200)
            self.client.post(url, {"amount": "500.00"}, content_type="application/json", headers=headers)
            provider.return_value.create_order.assert_called_once()
        self.assertEqual(Attempt.objects.get().state, "ready")
        self.assertEqual(self.pay({"amount":"100.00", "method":"cash"}).status_code, 409)
        headers["Idempotency-Key"] = str(uuid4())
        payload = dict(razorpay_order_id="order_B21Fixture", razorpay_payment_id="pay_B21Fixture",
                       razorpay_signature="0"*64)
        with patch("ledger.checkout_flows.RazorpayTest") as provider:
            provider.return_value.verify.return_value = Capture("order_B21Fixture", "pay_B21Fixture", Decimal("500"))
            url = f"/attempts/{ack.json()['id']}/verify/"
            self.assertEqual(self.client.post(url, payload, content_type="application/json", headers=headers).status_code,200)
            self.assertEqual(self.client.post(url, payload, content_type="application/json", headers=headers).status_code,200)
        self.assertEqual(Receipt.objects.count(), 1)
        self.assertEqual(Receipt.objects.get().amount, Decimal("500"))
