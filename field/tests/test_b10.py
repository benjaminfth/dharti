from datetime import date
from uuid import uuid4

from django.contrib.auth.models import User
from django.test import Client, TestCase

from desk.models import Event, Request
from desk.seed import seed_monsoon
from field.models import Fault, Machine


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
