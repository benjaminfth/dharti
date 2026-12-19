from datetime import date, timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.test import Client, TestCase

from django.utils import timezone

from desk.models import Event, Notice, Request, Slot
from desk.tests.dispatch import DispatchCase
from desk.seed import seed_monsoon
from field.models import Fault, Job, Machine
from ledger.models import Charge, Wage


class FaultTests(TestCase):
    def test_report_alert_replay_and_repair(self):
        seed_monsoon(date(2027, 6, 12), "synthetic")
        machine = Machine.objects.create(resource_id=1)
        client = Client(enforce_csrf_checks=True)
        client.force_login(User.objects.get(username="dispatcher"))
        client.get("/login/")
        path = f"/machines/{machine.pk}/fault/"
        key = str(uuid4())
        headers = {"Idempotency-Key": key, "X-CSRFToken": client.cookies["csrftoken"].value}
        payload = {"detail": "Hydraulic leak"}
        self.assertEqual(client.post(path, payload, content_type="application/json").status_code, 403)
        response = client.post(path, payload, content_type="application/json", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(client.post(path, payload, content_type="application/json",
                                     headers=headers).json(), response.json())
        self.assertTrue(Machine.objects.get(pk=machine.pk).down)
        self.assertContains(client.get("/fleet/"), "Hydraulic leak")
        self.assertEqual(Fault.objects.count(), 1)
        client.force_login(User.objects.get(username="mechanic"))
        headers["Idempotency-Key"] = str(uuid4())
        repair = f"/faults/{response.json()['id']}/repair/"
        self.assertEqual(client.post(repair, data="", content_type="application/json", headers=headers).status_code, 200)
        self.assertFalse(Machine.objects.get(pk=machine.pk).down)
        self.assertEqual(Request.objects.filter(state="reserved").count(), 0)
        self.assertEqual(Event.objects.filter(action__in=["fault", "repair"]).count(), 2)


class RecoveryIntegrationTests(DispatchCase):
    def test_interrupt_release_notify_and_repair(self):
        machine = Machine.objects.create(resource_id=1, meter=100)
        actor = User.objects.get(username="operator01")
        waiting = []
        for hours in (2, 6, 10, 14):
            start = timezone.now() + timedelta(hours=hours)
            booking = Request.objects.create(
                farmer=self.row.farmer, plot=self.row.plot, crop=self.row.crop,
                phone=self.row.phone, channel="call", service="rotavator", rate="1000.00",
                desired=start, latest=start + timedelta(hours=3), duration=120, travel=30,
                state="running" if hours == 2 else "reserved", version=3,
            )
            Slot.objects.bulk_create([
                Slot(request=booking, resource_id=unit, reason="booking",
                     start=start - timedelta(minutes=30), end=start + timedelta(hours=2))
                for unit in (1, 12, 26)
            ])
            waiting.append(booking.pk)
        job = Job.objects.create(
            machine=machine, attachment_id=12, operator=actor,
            request_id=waiting[0], initial=100, start=timezone.now() - timedelta(hours=2),
        )
        self.client.force_login(actor)
        path = f"/machines/{machine.pk}/fault/"
        body = {"detail": "Hydraulic leak", "reading": "102", "idle": "2"}
        key = uuid4()
        self.assertEqual(self.post(path, {**body, "reading": "99"}).status_code, 422)
        self.client.force_login(User.objects.get(username="operator02"))
        self.assertEqual(self.post(path, body).status_code, 404)
        self.client.force_login(actor)
        with patch.object(Event.objects, "create", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.post(path, body, key)
        job.refresh_from_db()
        machine.refresh_from_db()
        self.assertEqual(job.state, "running")
        self.assertFalse(machine.down)
        self.assertFalse(Fault.objects.exists())
        self.assertFalse(Wage.objects.exists())
        self.assertFalse(Notice.objects.exists())
        self.assertEqual(Slot.objects.filter(request_id__in=waiting, released=None).count(), 12)

        ack = self.post(path, body, key)
        self.assertEqual(ack.status_code, 200)
        self.assertEqual(self.post(path, body, key).json(), ack.json())
        self.assertEqual(self.post(path, body).status_code, 404)
        self.assertEqual(Request.objects.filter(pk__in=waiting, state="queued", version=4).count(), 4)
        self.assertEqual(Notice.objects.filter(request_id__in=waiting, state="pending", kind="change").count(), 4)
        self.assertEqual(Slot.objects.filter(request_id__in=waiting, released=None).count(), 0)
        job.refresh_from_db()
        machine.refresh_from_db()
        self.assertEqual((job.state, job.final - job.initial, job.idle), ("interrupted", 2, 2))
        self.assertEqual(list(Wage.objects.values_list("hours", "amount")), [(2, 300)])
        self.assertFalse(Charge.objects.exists())
        self.assertEqual((machine.down, machine.meter), (True, 102))
        self.client.force_login(self.owner)
        result = self.client.post(f"/faults/{ack.json()['id']}/repair/", data="",
                                  content_type="application/json", headers={"Idempotency-Key": str(uuid4())})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(Request.objects.filter(pk__in=waiting, state="queued").count(), 4)
        self.assertEqual(Slot.objects.filter(request_id__in=waiting, released=None).count(), 0)
