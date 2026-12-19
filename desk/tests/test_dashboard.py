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
