from uuid import uuid4

from django.contrib.auth.models import User
from django.test import Client

from desk.models import Event, Notice, Request, Slot
from desk.notices import read_notice
from shared.errors import Problem
from .dispatch import DispatchCase


class AccessTests(DispatchCase):
    path = "/requests/41/reserve/"

    def payload(self):
        return {"version": 2, "resources": self.ids, "start": self.start.isoformat()}

    def test_recheck_scope_before_replay(self):
        key = uuid4()
        data = self.payload()
        self.assertEqual(self.post(self.path, data, key).status_code, 401)
        self.client.force_login(self.staff)
        self.assertEqual(self.post("/requests/999999/reserve/", data).status_code, 404)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.staff)
        self.assertEqual(csrf.post(self.path, data, content_type="application/json",
                                   headers={"Idempotency-Key": str(key)}).status_code, 403)
        for value in (True, "2", 0, -4, 2**64):
            self.assertEqual(self.reserve(version=value).status_code, 400)
        self.assertEqual(self.reserve(actor=self.owner.pk).status_code, 400)
        self.assertEqual(self.reserve(start="2027-06-12T06:00:00").status_code, 400)
        self.assertFalse(Event.objects.exists())
        self.assertEqual(self.post(self.path, data, key).status_code, 200)
        self.assertEqual(self.reserve().json()["code"], "stale_version")
        self.assertEqual(self.post(self.path, {**data, "version": 3}, key).json()["code"],
                         "duplicate_reference")
        operator = User.objects.get(username="operator01")
        self.staff.groups.set(operator.groups.all())
        self.assertEqual(self.post(self.path, data, key).status_code, 403)
        with self.assertRaises(Problem):
            read_notice(self.staff, Notice.objects.get().pk)
        self.assertEqual(Event.objects.count(), 1)

    def test_concurrent_replay(self):
        key = uuid4()

        def attempt(_):
            client = Client()
            client.force_login(self.staff)
            response = client.post(self.path, self.payload(), content_type="application/json",
                                   headers={"Idempotency-Key": str(key)})
            return response.json()["event"]

        a, b = self.race(attempt)
        self.assertEqual(a, b)
        self.assertEqual(Notice.objects.count(), 1)
        self.assertEqual(Event.objects.count(), 1)
        self.assertEqual(Slot.objects.filter(request=self.row).count(), 3)

    def test_competing_operator_and_drill(self):
        # Different services prevent FIFO from hiding the collision.
        drill = Request.objects.filter(service="drill", desired=self.start).order_by("pk").first()

        def attempt(i):
            client = Client()
            client.force_login(self.staff)
            row = [self.row, drill][i]
            data = {**self.payload(), "resources": [self.ids, [2, 13, 26]][i]}
            response = client.post(f"/requests/{row.pk}/reserve/", data,
                                   content_type="application/json",
                                   headers={"Idempotency-Key": str(uuid4())})
            return response.status_code

        self.assertCountEqual(self.race(attempt), [200, 409])
        self.assertEqual(Notice.objects.count(), 1)
        self.assertEqual(Slot.objects.filter(resource_id=26, released=None).count(), 1)

    def test_ambiguous_operator_cannot_receive_work(self):
        self.client.force_login(self.staff)
        operator = User.objects.get(username="operator01")
        operator.groups.add(self.staff.groups.get())
        self.assertEqual(self.reserve().json()["code"], "slot_taken")
        self.assertFalse(Notice.objects.exists())
