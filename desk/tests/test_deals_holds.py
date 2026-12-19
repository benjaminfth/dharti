from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from desk.models import Notice, Request, Slot
from desk.queries import dashboard_context
from django.utils import timezone
from .dispatch import DispatchCase


class DealAndHoldTests(DispatchCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.staff)

    def test_group_pricing_and_separate_queue_ranks(self):
        group = Request.objects.filter(deal__isnull=False).order_by("created_at", "pk")
        self.assertEqual(group.count(), 20)
        marks = []
        for row in group:
            day = timezone.localdate(row.desired)
            marks.append(dashboard_context(day)["labels"][row.pk]["rank"])
        self.assertEqual(marks, list(range(1, 21)))
        terms = {"name": "Test rate", "village": self.row.plot.village_id,
                 "service": "rotavator", "rate": "875.00"}
        deal = self.post("/deals/", terms).json()["id"]
        pk = self.post("/leads/", {"phone": self.row.phone, "channel": "group"}).json()["id"]
        data = {"version": 1, "farmer": self.row.farmer_id, "plot": self.row.plot_id,
                "crop": "soybean", "service": "rotavator", "deal": deal, "travel": 30,
                "desired": self.start.isoformat(), "latest": self.row.latest.isoformat(),
                "duration": 90}
        self.assertEqual(self.post(f"/requests/{pk}/queue/", {**data, "service": "drill"}).status_code, 422)
        self.assertEqual(self.post(f"/requests/{pk}/queue/", data).status_code, 200)
        self.assertEqual(Request.objects.get(pk=pk).rate, Decimal("875.00"))

    def test_hold_releases_bundle_and_preserves_arrival_on_replay(self):
        self.assertEqual(self.reserve().status_code, 200)
        path = "/requests/41/hold/"
        data = {"version": 3, "hold": True, "reason": "Rain"}
        key = uuid4()
        first = self.post(path, data, key)
        self.assertEqual(first.json()["status"], "held")
        self.assertEqual(self.post(path, data, key).json(), first.json())
        self.assertEqual(Slot.objects.filter(request_id=41, released__isnull=False).count(), 3)
        self.assertEqual(Notice.objects.get(request_id=41, state="pending").kind, "change")
        arrival = self.row.created_at
        self.assertEqual(self.post(path, {**data, "hold": False}).status_code, 409)
        self.assertEqual(self.post(path, {"version": 4, "hold": False, "reason": "Dry"}).status_code, 200)
        self.row.refresh_from_db()
        self.assertEqual((self.row.created_at, self.row.state), (arrival, "queued"))
        self.assertFalse(Slot.objects.filter(request_id=41, released=None).exists())
        self.assertFalse(Notice.objects.filter(request_id=41, state="pending").exists())
