from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from django.middleware.csrf import get_token
from django.test import RequestFactory, SimpleTestCase

from shared.errors import Problem
from . import notices
from .booking import booking_text
from .delivery import Dispatch, Sandbox

PHONE = "+12025550123"
SID = "SM" + "a" * 32
ENV = dict(TWILIO_ACCOUNT_SID="AC" + "0" * 32, TWILIO_AUTH_TOKEN="test",
           TWILIO_WHATSAPP_FROM="+12025550124", DEMO_PHONE=PHONE)


def actor(role):
    user = SimpleNamespace(is_authenticated=True, is_active=True, groups=Mock())
    user.groups.filter.return_value.values_list.return_value = [role]
    return user


@patch.dict(os.environ, ENV)
class DeliveryTests(SimpleTestCase):
    def setUp(self):
        self.token = uuid4()
        self.request = RequestFactory().post("/", b"", content_type="application/json",
                                             HTTP_IDEMPOTENCY_KEY=str(self.token))
        self.request.user = actor("D")
        self.request.META["HTTP_X_CSRFTOKEN"] = get_token(self.request)
        self.request.COOKIES["csrftoken"] = self.request.META["CSRF_COOKIE"]
        self.desk = self.enterContext(patch.object(notices, "services")).return_value
        self.messages = self.enterContext(patch("desk.whatsapp.delivery.Client")).return_value.messages
        self.claim = Dispatch(8, PHONE, "पुष्टि", True, True, True, False, True, True)
        self.desk.claim_notice.return_value = self.claim
        self.desk.record_result.side_effect = lambda user, token, pk, state, sid: {
            "id": pk, "status": state, "event": 1, "sid": sid, "recipient": PHONE,
        }

    def test_local_booking(self):
        terms = dict(name="राम", start=datetime(2027, 6, 11, 21, 45, tzinfo=timezone.utc),
                     service="rotavator", rate=Decimal("1000.50"), reference=41)
        body = booking_text(**terms)
        for part in ("राम", "12 जून 2027", "रात 3:15", "रोटावेटर", "₹1,000.50", "प्रति घंटा", "41"):
            self.assertIn(part, body)
        with self.assertRaises(ValueError):
            booking_text(**{**terms, "rate": 1000.5})

    def test_replay_and_stale_never_send(self):
        ack = {"id": 8, "event": 1, "status": "sending"}
        self.desk.claim_notice.side_effect = [self.claim, ack, {**ack, "status": "suppressed"}]
        self.messages.create.return_value = SimpleNamespace(sid=SID, status="queued")
        result = notices.send(self.request, 8)
        self.assertEqual(json.loads(result.content), {**ack, "status": "queued"})
        notices.send(self.request, 8)
        notices.send(self.request, 8)
        self.messages.create.assert_called_once_with(
            body=self.claim.body, to="whatsapp:" + PHONE, from_="whatsapp:+12025550124")
        self.desk.record_result.assert_called_once()
        args = self.desk.record_result.call_args.args
        self.assertNotEqual(args[1], self.token)
        self.assertEqual(args[2:], (8, "queued", SID))

    def test_ineligible(self):
        sandbox = Sandbox()
        for change in (dict(joined=False), dict(verified=False), dict(consent=False),
                       dict(current=False), dict(opted_out=True), dict(in_window=False),
                       dict(recipient="+12025550125"), dict(notice_id=9)):
            self.assertEqual(sandbox.send(8, replace(self.claim, **change)), ("suppressed", None))
        self.messages.create.assert_not_called()

    def test_timeout(self):
        self.messages.create.side_effect = TimeoutError()
        notices.send(self.request, 8)
        self.messages.create.assert_called_once()
        self.assertEqual(self.desk.record_result.call_args.args[3:], ("uncertain", None))

    def test_stored_sid(self):
        notice = {"id": 8, "sid": SID, "state": "sent"}
        self.desk.read_notice.return_value = notice
        self.messages.return_value.fetch.return_value = SimpleNamespace(sid=SID, status="delivered")
        notices.refresh(self.request, 8)
        self.messages.assert_called_once_with(SID)
        self.desk.record_result.assert_called_once_with(self.request.user, self.token, 8, "delivered", SID)
        notice.update(sid=None, state="uncertain")
        with self.assertRaises(Problem):
            notices.refresh(self.request, 8)
        self.messages.create.assert_not_called()

    def test_protected(self):
        self.request.user = actor("F")
        with self.assertRaises(Problem) as error:
            notices.send(self.request, 8)
        self.assertEqual(error.exception.status, 403)
        self.request.user = actor("O")
        self.request.META.pop("HTTP_IDEMPOTENCY_KEY")
        with self.assertRaises(Problem):
            notices.send(self.request, 8)
        self.assertEqual(notices.send(RequestFactory().post("/"), 8).status_code, 403)
        self.desk.claim_notice.assert_not_called()
