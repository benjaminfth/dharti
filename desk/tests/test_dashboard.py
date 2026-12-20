from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.contrib.sessions.models import Session
from django.test import TestCase
from django.utils import timezone

from desk.models import Event, Farmer, Request, Resource, Slot, Village
from desk.queries import midnight


class DashboardTests(TestCase):
    def setUp(self):
        self.actor = User.objects.create_user("desk-test")
        self.actor.groups.add(Group.objects.create(name="D"))
        self.client.force_login(self.actor)
        self.today = timezone.localdate()
        self.day = self.today + timedelta(days=1)
        self.start = midnight(self.day)
        self.api = f"/api/board/?day={self.day}"
        self.tractor = Resource.objects.create(code="T03", kind="tractor")

    def test_access_and_expiry(self):
        for path in ("/board/", self.api, "/api/desk/"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(self.client.get("/owner/").status_code, 403)
        self.actor.groups.set([Group.objects.create(name="O")])
        self.assertContains(self.client.get("/owner/"), "Owner overview")
        self.actor.groups.set([Group.objects.create(name="F")])
        for path in ("/board/", self.api, "/api/desk/"):
            self.assertEqual(self.client.get(path).status_code, 403)
        Session.objects.update(expire_date=timezone.now()-timedelta(seconds=1))
        for path in ("/board/", self.api, "/api/desk/"):
            self.assertEqual(self.client.get(path).status_code, 401)

    def test_slot_boundaries_and_read_only(self):
        for start, end, released in [(-1, 0, None), (24, 25, None), (0, 1, self.start)]:
            Slot.objects.create(resource=self.tractor, reason="leave", released=released,
                                start=self.start+timedelta(hours=start),
                                end=self.start+timedelta(hours=end))
        result = self.client.get(self.api).json()
        self.assertEqual(result["items"][0]["status"], "available")
        self.assertEqual(result["slots"], [])
        Slot.objects.create(resource=self.tractor, reason="leave", start=self.start,
                            end=self.start+timedelta(hours=1))
        result = self.client.get(self.api).json()
        self.assertEqual(result["items"][0]["status"], "leave")
        self.assertEqual(result["slots"][0]["resource"], self.tractor.pk)
        self.assertFalse(self.client.get(self.api+"&kind=operator").json()["items"])
        self.assertFalse(Event.objects.exists())

    def test_workday_and_page(self):
        village = Village.objects.create(name="Simrol", district="Indore")
        farmer = Farmer.objects.create(phone="+910000000001", name="Sample", village=village)
        for hour in (0, 23, 24):
            Request.objects.create(farmer=farmer, channel="call", phone=farmer.phone,
                                   service="tool", tool_type="SPR", travel=0,
                                   desired=self.start+timedelta(hours=hour),
                                   latest=self.start+timedelta(hours=hour+1), duration=60,
                                   state="queued", rate=300)
        self.assertEqual(self.client.get("/board/").context["dashboard"]["day"], self.day)
        self.assertEqual(len(self.client.get(self.api).json()["queue"]), 2)
        Request.objects.bulk_create([Request(phone=farmer.phone, channel="call") for _ in range(26)])
        page = self.client.get("/api/desk/?state=lead&page=1").json()
        self.assertEqual(len(page["items"]), 25)
        self.assertTrue(page["has_more"])
        self.assertFalse(page["farmers"])
        self.assertEqual(len(self.client.get("/api/desk/?q=sample").json()["items"]), 3)

    def test_bad_filters(self):
        for path in ("/api/board/", self.api+"&day=1", self.api+"&kind=other",
                     "/api/desk/?page=-1", "/api/desk/?sort=name", "/api/desk/?foo=1"):
            self.assertEqual(self.client.get(path).status_code, 400)

    def test_past_vs_future_and_farmer_requests(self):
        from desk.queries import dashboard_context
        village = Village.objects.create(name="Simrol", district="Indore")
        farmer = Farmer.objects.create(phone="+910000000002", name="Kisan", village=village)
        yesterday = self.today - timedelta(days=1)
        past_start = midnight(yesterday) + timedelta(hours=8)
        past_queued = Request.objects.create(
            farmer=farmer, channel="call", phone=farmer.phone,
            service="tool", tool_type="SPR", travel=0,
            desired=past_start, latest=past_start + timedelta(hours=2),
            duration=60, state="queued", rate=300,
        )
        past_done = Request.objects.create(
            farmer=farmer, channel="call", phone=farmer.phone,
            service="tool", tool_type="SPR", travel=0,
            desired=past_start, latest=past_start + timedelta(hours=2),
            duration=60, state="done", rate=300,
        )
        Slot.objects.create(
            resource=self.tractor, request=past_done, reason="booking",
            start=past_start, end=past_start + timedelta(hours=1), released=past_start + timedelta(hours=1),
        )
        future_queued = Request.objects.create(
            farmer=farmer, channel="call", phone=farmer.phone,
            service="tool", tool_type="SPR", travel=0,
            desired=self.start + timedelta(hours=6), latest=self.start + timedelta(hours=8),
            duration=60, state="queued", rate=300,
        )
        later_queued = Request.objects.create(
            farmer=farmer, channel="portal", phone=farmer.phone,
            service="tool", tool_type="PMP", travel=0,
            desired=self.start + timedelta(days=2, hours=6),
            latest=self.start + timedelta(days=2, hours=8),
            duration=60, state="queued", rate=300,
        )
        future_reserved = Request.objects.create(
            farmer=farmer, channel="call", phone=farmer.phone,
            service="tool", tool_type="SPR", travel=0,
            desired=self.start + timedelta(hours=9), latest=self.start + timedelta(hours=12),
            duration=60, state="reserved", rate=300,
        )
        Slot.objects.create(
            resource=self.tractor, request=future_reserved, reason="booking",
            start=self.start + timedelta(hours=9), end=self.start + timedelta(hours=10),
        )

        # Previous date: only assigned/dispatched items, never queued items.
        self.assertEqual(self.client.get(f"/api/board/?day={yesterday}").json()["queue"], [])
        past_ctx = dashboard_context(yesterday)
        self.assertTrue(past_ctx["is_past"])
        self.assertEqual([item["id"] for item in past_ctx["dispatched"]], [past_done.pk])
        self.assertEqual(
            [item["id"] for item in past_ctx["farmer_requests"][str(farmer.pk)]],
            [past_done.pk],
        )
        self.assertNotIn(past_queued.pk, [item["id"] for item in past_ctx["dispatched"]])

        # Future date: queued + dispatched, and per-farmer listing includes all requests.
        future_board = self.client.get(self.api).json()
        self.assertEqual([item["id"] for item in future_board["queue"]], [future_queued.pk])
        future_ctx = dashboard_context(self.day)
        self.assertFalse(future_ctx["is_past"])
        self.assertEqual([item["id"] for item in future_ctx["dispatched"]], [future_reserved.pk])
        self.assertEqual(
            {item["id"] for item in future_ctx["farmer_requests"][str(farmer.pk)]},
            {past_queued.pk, past_done.pk, future_queued.pk, later_queued.pk, future_reserved.pk},
        )

    def test_owner_overview_summary_and_scope(self):
        from decimal import Decimal
        from ledger.models import Charge
        village = Village.objects.create(name="Simrol", district="Indore")
        farmer = Farmer.objects.create(phone="+910000000003", name="OwnerTest", village=village)
        req = Request.objects.create(
            farmer=farmer, channel="call", phone=farmer.phone,
            service="tool", tool_type="SPR", travel=0,
            desired=self.start + timedelta(hours=6), latest=self.start + timedelta(hours=8),
            duration=60, state="queued", rate=300,
        )
        Charge.objects.create(
            request=req, village=village, kind="tool_base",
            quantity=Decimal("1"), rate=Decimal("300.00"), amount=Decimal("300.00"), unit="day",
        )
        self.assertNotIn("owner_summary", self.client.get("/board/").context["dashboard"])

        self.actor.groups.set([Group.objects.create(name="O")])
        resp = self.client.get(f"/owner/?day={self.day}")
        self.assertEqual(resp.status_code, 200)
        summary = resp.context["dashboard"]["owner_summary"]
        self.assertEqual(summary["day_stats"]["queued"], 1)
        self.assertEqual(len(summary["week_series"]), 7)
        self.assertEqual(summary["finances"]["billed_7d"], "300.00")
        self.assertEqual(summary["finances"]["total_outstanding"], "300.00")
        self.assertEqual(summary["finances"]["village_dues"], [{"name": "Simrol", "due": "300.00"}])
        self.assertEqual(summary["top_villages"], [{"name": "Simrol", "count": 1}])
