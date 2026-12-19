from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.db import connections
from django.test import Client, TransactionTestCase, override_settings
from django.utils import timezone

from desk.booking import transition
from desk.models import Event, Gate, Request, Resource, Slot
from desk.seed import seed_monsoon
from field.custody import checkout
from field.models import Loan
from ledger.models import Charge
from field.queries import occupied_tools
from shared.errors import Problem


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class CounterTests(TransactionTestCase):
    def setUp(self):
        Gate.objects.get_or_create(pk=1, defaults={"label": "gate"})
        seed_monsoon(date(2027, 6, 1), "synthetic")
        self.actor = User.objects.get(username="dispatcher")
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.actor)
        self.client.get("/login/")
        self.start = timezone.make_aware(datetime(2027, 6, 1, 6))
        self.clock = patch("field.custody.counter_time", return_value=self.start).start()
        self.addCleanup(patch.stopall)
        self.booking = Request.objects.filter(service="tool").first()
        self.booking.duration = 2880
        self.booking.save(update_fields=["duration"])
        response = self.post(f"/requests/{self.booking.pk}/reserve/", {
            "version": self.booking.version, "resources": [Resource.objects.get(code="SPR01").pk],
            "start": self.start.isoformat(),
        })
        self.assertEqual(response.status_code, 200, response.content)
        self.slot = Slot.objects.get(request=self.booking)
        self.url = f"/requests/{self.booking.pk}/checkout/"
        self.issue = dict(condition="Clean", due="2027-06-03", deposit="1000.00")
        self.receive = dict(condition="Dented", damage="250.00")

    def post(self, url, body, key=None, csrf=True):
        headers = {"Idempotency-Key": str(key or uuid4())}
        if csrf:
            headers["X-CSRFToken"] = self.client.cookies["csrftoken"].value
        return self.client.post(url, body, content_type="application/json", headers=headers)

    def test_counter(self):
        key = uuid4()
        first = self.post(self.url, self.issue, key).json()
        self.assertEqual(first["status"], "out")
        self.assertEqual(occupied_tools([self.slot.resource_id]), {self.slot.resource_id})
        self.assertEqual(self.post(self.url, self.issue, key).json(), first)
        self.assertEqual(self.post(self.url, self.issue).status_code, 409)
        self.clock.return_value += timedelta(days=5)
        page = self.client.get("/tools/?overdue=true")
        self.assertEqual(page.context["dashboard"]["counter"]["items"][0]["late"], 3)
        self.assertEqual(self.client.get("/api/tools/?q=SPR01").json()["items"][0]["id"], first["id"])
        url = f"/loans/{first['id']}/return/"
        self.assertEqual(self.post(url, dict(self.receive, damage="1000.01")).status_code, 422)
        key = uuid4()
        with patch.object(Event.objects, "create", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.post(url, self.receive, key)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.state, "out")
        self.assertFalse(Event.objects.filter(token=key).exists())
        self.assertIsNone(Loan.objects.get().returned)
        ack = self.post(url, self.receive, key)
        self.assertEqual(ack.status_code, 200)
        self.assertEqual(self.post(url, self.receive, key).json(), ack.json())
        self.assertEqual(self.post(url, dict(self.receive, damage="0.00"), key).status_code, 409)
        self.assertEqual(self.post(url, self.receive).json()["code"], "already_closed")
        self.booking.refresh_from_db()
        self.assertEqual((self.booking.state, self.booking.version), ("done", 5))
        self.assertEqual(Loan.objects.get().refund, 750)
        charges = list(Charge.objects.filter(request=self.booking).order_by("kind")
                       .values_list("kind", "amount"))
        self.assertEqual(charges, [("tool_base", 600), ("tool_late", 900)])
        self.assertFalse(occupied_tools([self.slot.resource_id]))
        self.assertContains(self.client.get("/tools/"), '"refund": "750.00"')
        self.assertEqual(self.client.get("/api/tools/?overdue=true").json()["items"], [])
        self.assertEqual(Event.objects.filter(action="return").count(), 1)

    def test_validation_and_access(self):
        self.assertEqual(self.post(self.url, self.issue, csrf=False).status_code, 403)
        for change in [dict(deposit="999.00"), dict(due="2027-06-01"), dict(due="2027-06-04"),
                       dict(condition=" ")]:
            self.assertEqual(self.post(self.url, self.issue | change).status_code, 422)
        self.assertEqual(self.post("/requests/41/checkout/", self.issue).status_code, 404)
        self.client.force_login(User.objects.get(username="operator01"))
        self.assertEqual(self.post(self.url, self.issue).status_code, 403)
        self.assertEqual(self.client.get("/tools/").status_code, 403)
        self.assertEqual(Client().get("/api/tools/").status_code, 401)
        self.assertFalse(Loan.objects.exists())

    def test_wrong_tag_and_early_return(self):
        self.booking.tool_type = "PMP"
        self.booking.save(update_fields=["tool_type"])
        self.assertEqual(self.post(self.url, self.issue).status_code, 409)
        self.booking.tool_type = "SPR"
        self.booking.save(update_fields=["tool_type"])
        ack = self.post(self.url, self.issue).json()
        self.client.force_login(User.objects.get(username="owner"))
        url = f"/loans/{ack['id']}/return/"
        self.assertEqual(self.post(url, self.receive, csrf=False).status_code, 403)
        self.assertEqual(self.post(url, dict(self.receive, damage="0.00")).status_code, 200)
        loan = Loan.objects.get()
        self.assertEqual(loan.refund, 1000)
        self.assertEqual(loan.late_days(date(2027, 7, 1)), 0)
        self.assertEqual((loan.due - loan.issued).days, 2)

    def test_parallel_issue(self):
        other = Request.objects.filter(service="tool", state="queued").first()
        transition(other, "reserved")
        Slot.objects.create(request=other, resource=self.slot.resource, start=self.slot.start,
                            end=self.slot.end, reason="booking")
        barrier = Barrier(2)

        def issue(pk):
            try:
                barrier.wait(timeout=5)
                return checkout(actor_id=self.actor.pk, request_id=pk, token=uuid4(),
                                payload=self.issue)["status"]
            except Problem as error:
                return error.data["code"]
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(issue, [other.pk, self.booking.pk]), ["out", "slot_taken"])
        self.assertEqual(Loan.objects.count(), 1)
