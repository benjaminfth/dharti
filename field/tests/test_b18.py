from decimal import Decimal
from hmac import digest
from unittest import skipUnless
from unittest.mock import Mock, patch
from uuid import uuid4

from django.apps import apps
from django.db import transaction
from django.test import SimpleTestCase
from requests.exceptions import Timeout

from desk.models import Event
from desk.tests.dispatch import DispatchCase
from field.models import Job, Machine
from ledger.checkout import Capture, RazorpayTest
from shared.errors import Problem


ORDER = "order_B18Fixture"
PAYMENT = "pay_B18Fixture"
AMOUNT = Decimal("500.00")
SECRET = "synthetic-fixture-only"
CALLBACK = {
    "razorpay_order_id": ORDER,
    "razorpay_payment_id": PAYMENT,
    "razorpay_signature": digest(SECRET.encode(), f"{ORDER}|{PAYMENT}".encode(), "sha256").hex(),
}
CAPTURED = {"id": PAYMENT, "order_id": ORDER, "amount": 50000, "currency": "INR",
            "status": "captured", "captured": True, "amount_refunded": 0}


def test_client():
    with patch.dict("os.environ", {"RAZORPAY_KEY_ID": "rzp_test_B18Fixture",
                                  "RAZORPAY_KEY_SECRET": SECRET}):
        client = RazorpayTest()
    client._client.session = Mock()
    return client


def provider_response(body):
    return Mock(status_code=200, json=Mock(return_value=body))


class ProviderTests(SimpleTestCase):
    def test_live_or_blank_credentials_are_rejected(self):
        for key, secret in [("rzp_live_Fixture", SECRET), ("rzp_test_Fixture", "")]:
            with patch.dict("os.environ", {"RAZORPAY_KEY_ID": key, "RAZORPAY_KEY_SECRET": secret}):
                with self.assertRaises(Problem) as error:
                    RazorpayTest()
                self.assertEqual(error.exception.status, 503)

    def test_order_uses_integer_paise_and_stable_receipt(self):
        client = test_client()
        order = {"id": ORDER, "amount": 50000, "currency": "INR",
                 "receipt": "dharti-attempt-21", "status": "created"}
        session = client._client.session
        session.post.return_value = provider_response(order)
        self.assertEqual(client.create_order(attempt_id=21, amount=AMOUNT), ORDER)
        sent = session.post.call_args
        self.assertEqual(sent.args[0], "https://api.razorpay.com/v1/orders")
        self.assertIn('"amount": 50000', sent.kwargs["data"])
        self.assertIn('"receipt": "dharti-attempt-21"', sent.kwargs["data"])
        self.assertFalse(sent.kwargs["allow_redirects"])
        self.assertEqual(sent.kwargs["timeout"], (3, 10))
        session.post.reset_mock()
        session.post.side_effect = Timeout
        with self.assertRaises(Problem) as error:
            client.create_order(attempt_id=21, amount=AMOUNT)
        self.assertEqual(error.exception.data["code"], "payment_review")
        session.post.assert_called_once()

    def test_signature_and_order_checked_before_fetch(self):
        client = test_client()
        for payload in ({**CALLBACK, "razorpay_order_id": "order_Different"},
                        {**CALLBACK, "razorpay_signature": "0" * 64}):
            with self.assertRaises(Problem) as error:
                client.verify(order_id=ORDER, amount=AMOUNT, payload=payload)
            self.assertEqual(error.exception.status, 422)
        client._client.session.get.assert_not_called()

    def test_capture_must_match_all_stored_terms(self):
        client = test_client()
        session = client._client.session
        for changes in (
            {"currency": "USD"}, {"order_id": "order_Different"}, {"id": "pay_Different"},
            {"amount": 50001}, {"amount": 50000.0}, {"status": "authorized", "captured": False},
            {"captured": False}, {"amount_refunded": 100},
        ):
            with self.subTest(changes=changes), self.assertRaises(Problem) as error:
                session.get.return_value = provider_response({**CAPTURED, **changes})
                client.verify(order_id=ORDER, amount=AMOUNT, payload=CALLBACK)
            self.assertEqual(error.exception.data["code"], "payment_review")
        session.get.return_value = provider_response(CAPTURED)
        self.assertEqual(client.verify(order_id=ORDER, amount=AMOUNT, payload=CALLBACK),
                         Capture(ORDER, PAYMENT, AMOUNT))


@skipUnless(apps.is_installed("ledger"), "Enable draft ledger only in the isolated B18 test process.")
class CheckoutPostingTests(DispatchCase):
    def test_review_rollback_and_parallel_credit(self):
        from ledger.checkout_posting import ensure_collectible, post_capture
        from ledger.models import Attempt, Charge, Receipt

        machine = Machine.objects.create(resource_id=1)
        job = Job.objects.create(request=self.row, operator=self.staff, machine=machine,
                                 start=self.start, initial=100)
        charge = Charge.objects.create(request=self.row, job=job, machine=machine,
                                       village=self.row.farmer.village, quantity=3,
                                       rate=1000, amount=3000)
        attempt = Attempt.objects.create(charge=charge, actor=self.staff, amount=AMOUNT,
                                         order_id=ORDER, state="review")
        with self.assertRaises(Problem) as pending:
            ensure_collectible(charge)
        self.assertEqual(pending.exception.data["code"], "payment_review")

        client = test_client()
        client._client.session.get.return_value = provider_response(CAPTURED)
        with transaction.atomic(), self.assertRaises(RuntimeError):
            client.verify(order_id=ORDER, amount=AMOUNT, payload=CALLBACK)
        client._client.session.get.assert_not_called()
        capture = client.verify(order_id=ORDER, amount=AMOUNT, payload=CALLBACK)
        key = uuid4()

        def post(token):
            return post_capture(actor_id=self.staff.pk, attempt_id=attempt.pk, token=token,
                                capture=capture)

        with patch.object(Event.objects, "create", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                post(key)
        attempt.refresh_from_db()
        self.assertEqual(attempt.state, "review")
        self.assertFalse(Receipt.objects.exists())
        self.assertFalse(Event.objects.filter(token=key).exists())

        tokens = (key, uuid4())
        first, second = self.race(lambda i: post(tokens[i]))
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(post(key), first)
        self.assertEqual(Receipt.objects.count(), 1)
        self.assertEqual(Receipt.objects.get().amount, AMOUNT)
        attempt.refresh_from_db()
        self.assertEqual((attempt.state, attempt.payment_id), ("posted", PAYMENT))
        ensure_collectible(charge)

        from ledger.checkout_flows import verify
        rejected = Mock()
        rejected.verify.side_effect = Problem(422, "invalid_signature", "Bad signature.")
        with patch("ledger.checkout_flows.RazorpayTest", return_value=rejected):
            with self.assertRaises(Problem) as error:
                verify(actor_id=self.staff.pk, attempt_id=attempt.pk, token=uuid4(),
                       payload={**CALLBACK, "razorpay_signature": "0" * 64})
        self.assertEqual(error.exception.data["code"], "invalid_signature")
        rejected.verify.assert_called_once()
        self.assertEqual(Receipt.objects.count(), 1)
