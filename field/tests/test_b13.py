from decimal import Decimal

from django.contrib.auth.models import User
from django.test import Client

from desk.models import Event
from desk.tests.dispatch import DispatchCase
from field.models import Job, Machine
from ledger.pricing import work_quote


class WorkQuoteTests(DispatchCase):
    def test_scoped_preview_and_retry_do_not_write(self):
        from desk.tests.dispatch import assign_slots
        assign_slots()
        actor = User.objects.get(username="operator01")
        self.row.state = "running"
        self.row.save(update_fields=["state"])
        machine = Machine.objects.create(resource_id=1, meter=100)
        visit = Job.objects.create(operator=actor, request=self.row, initial=100,
                                   machine=machine, start=self.start)
        client = Client(enforce_csrf_checks=True)
        client.force_login(actor)
        client.get("/login/")
        path = f"/jobs/{visit.pk}/quote/"
        data = {"final": "104", "idle": "1", "acres": "3"}

        def post(body=None, csrf=True):
            headers = {"X-CSRFToken": client.cookies["csrftoken"].value} if csrf else {}
            return client.post(path, body or data, content_type="application/json", headers=headers)

        self.assertEqual(post(csrf=False).status_code, 403)
        response = post()
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response.json(), {"job": visit.pk, "quantity": "3.000000",
                                           "unit": "hour", "rate": "1000.00", "amount": "3000.00"})
        self.assertEqual(post().json(), response.json())
        self.assertEqual(post({**data, "idle": "4"}).status_code, 422)
        self.assertEqual(post({**data, "rate": "1.00"}).status_code, 400)
        client.force_login(User.objects.get(username="operator02"))
        self.assertEqual(post().status_code, 404)
        client.force_login(self.owner)
        self.assertEqual(post().status_code, 403)
        client.force_login(actor)
        visit.refresh_from_db()
        machine.refresh_from_db()
        self.assertEqual(machine.meter, 100)
        self.assertIsNone(visit.final)
        visit.state, visit.end, visit.final = "interrupted", self.start, 100
        visit.save(update_fields=["state", "end", "final"])
        self.assertEqual(post().status_code, 409)
        self.assertFalse(Event.objects.exists())

    def test_area_and_half_up(self):
        terms = dict(initial=Decimal("100"), final=Decimal("101.234565"),
                     idle=Decimal("0"), acres=Decimal("3"))
        hourly = work_quote(**terms, service="rotavator", rate=Decimal("1000.00"))
        self.assertEqual(hourly["amount"], "1234.57")
        area = work_quote(**terms, service="drill", rate=Decimal("850.00"))
        self.assertEqual((area["unit"], area["amount"]), ("acre", "2550.00"))
