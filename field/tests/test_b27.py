from django.contrib.auth.models import User
from django.test import Client

from desk.models import Event
from desk.tests.dispatch import DispatchCase
from field.models import Job, Machine
from ledger.pricing import work_quote


class QuoteContractTests(DispatchCase):
    def test_scoped_preview_matches_posting_terms_without_write(self):
        actor = User.objects.get(username="operator01")
        other = User.objects.get(username="operator02")
        self.row.state = "running"
        self.row.save(update_fields=["state"])
        from desk.tests.dispatch import assign_slots
        assign_slots()
        job = Job.objects.create(operator=actor, request=self.row, initial=100,
                                 machine=Machine.objects.create(resource_id=1), start=self.start)
        client = Client(enforce_csrf_checks=True)
        client.force_login(actor)
        client.get("/login/")
        url = f"/jobs/{job.pk}/quote/"
        data = {"final": "104", "idle": "1", "acres": "3"}
        self.assertEqual(client.post(url, data, content_type="application/json").status_code, 403)
        response = client.post(url, data, content_type="application/json",
                               HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json(), {"job": job.pk, **work_quote(
            initial=job.initial, final=104, idle=1, acres=3,
            service=self.row.service, rate=self.row.rate)})
        self.assertFalse(Event.objects.exists())
        job.refresh_from_db()
        self.assertIsNone(job.final)
        client.force_login(other)
        self.assertEqual(client.post(url, data, content_type="application/json",
                                     HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value).status_code, 404)
