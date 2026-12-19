from datetime import date
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from PIL import Image

from desk.models import Event, Request
from desk.seed import seed_monsoon
from field.models import Job, Machine
from ledger.models import Charge, Wage


@override_settings(WAGE_RATE="150.00", PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PostingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_monsoon(date(2027, 6, 12), "synthetic")
        cls.operator = User.objects.get(username="operator01")
        machine = Machine.objects.create(resource_id=1, meter=100)
        Request.objects.filter(pk=41).update(state="running")
        from desk.tests.dispatch import assign_slots
        assign_slots()
        cls.visit = Job.objects.create(request_id=41, operator=cls.operator, machine=machine,
                                       start=timezone.now(), initial=100)

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.operator)
        self.client.get("/login/")
        self.token = str(uuid4())

    def submit(self):
        image = BytesIO()
        Image.new("RGB", (8, 8), color="green").save(image, format="PNG")
        return self.client.post(f"/jobs/{self.visit.pk}/finish/", {
            "final": "104", "idle": "1", "acres": "3", "assent": "true",
            "photo": SimpleUploadedFile("field.png", image.getvalue(), "image/png"),
        }, headers={"Idempotency-Key": self.token,
                    "X-CSRFToken": self.client.cookies["csrftoken"].value})

    def test_retry_after_wage_failure_and_replay(self):
        with patch("ledger.posting.Wage.objects.create", side_effect=RuntimeError("wage failure")):
            with self.assertRaisesMessage(RuntimeError, "wage failure"):
                self.submit()
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.state, "running")
        self.assertEqual(self.visit.request.state, "running")
        self.assertEqual(self.visit.machine.meter, 100)
        self.assertFalse(Charge.objects.exists())
        self.assertFalse(Wage.objects.exists())
        self.assertFalse(Event.objects.filter(action="finish").exists())

        response = self.submit()
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.submit().json(), response.json())
        charge, wage = Charge.objects.get(), Wage.objects.get()
        self.assertEqual((charge.quantity, charge.amount), (Decimal("3"), Decimal("3000")))
        self.assertEqual((wage.hours, wage.amount), (Decimal("4"), Decimal("600")))
        self.assertEqual(charge.job_id, wage.job_id)
        self.assertEqual(Event.objects.filter(action="finish").count(), 1)
