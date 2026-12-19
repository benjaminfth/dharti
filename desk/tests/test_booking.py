from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from ledger.models import Charge, Wage
from PIL import Image

from desk.models import Event, Notice, Slot
from field.models import Job, Machine
from .dispatch import DispatchCase


class BookingTests(DispatchCase):
    def test_reserve_start_finish_rollback_and_replay(self):
        machine = Machine.objects.create(resource_id=1, meter=100)
        self.client.force_login(self.staff)
        self.assertEqual(self.reserve().json()["status"], "reserved")
        self.assertEqual(Notice.objects.count(), 1)
        url = "/api/work/?day=2027-06-12"
        self.client.force_login(User.objects.get(username="operator02"))
        self.assertFalse(self.client.get(url).json()["items"])
        start = "/requests/41/start/"
        data = {"version": 3, "initial": "100"}
        self.assertEqual(self.post(start, data).status_code, 404)
        self.client.force_login(User.objects.get(username="operator01"))
        self.assertEqual(self.client.get(url).json()["items"][0]["request"], 41)
        with patch("field.services.now", return_value=self.start):
            job = self.post(start, data).json()["id"]
            # The synthetic visit ends after its scheduled start.
        clock = patch("field.services.now", return_value=self.start + timedelta(hours=4))
        clock.start()
        self.addCleanup(clock.stop)
        token = str(uuid4())

        def finish():
            photo = BytesIO()
            Image.new("RGB", (8, 8)).save(photo, format="PNG")
            return self.client.post(f"/jobs/{job}/finish/", {
                "final": "104", "idle": "1", "acres": "3", "assent": "true",
                "photo": SimpleUploadedFile("test.png", photo.getvalue(), "image/png"),
            }, headers={"Idempotency-Key": token})

        with override_settings(WAGE_RATE=""):
            self.assertEqual(finish().status_code, 503)
        self.assertFalse(Charge.objects.filter(job_id=job).exists())
        self.assertFalse(Wage.objects.filter(job_id=job).exists())
        self.assertFalse(Event.objects.filter(token=token).exists())
        self.row.refresh_from_db()
        machine.refresh_from_db()
        self.assertEqual(machine.meter, 100)
        self.assertEqual(self.row.state, "running")
        self.assertEqual(Job.objects.get().state, "running")
        self.assertEqual(Slot.objects.filter(request=self.row, released=None).count(), 3)

        with override_settings(WAGE_RATE="150.00"):
            result = finish()
            self.assertEqual(result.status_code, 200, result.content)
            self.assertEqual(finish().json(), result.json())
        self.row.refresh_from_db()
        machine.refresh_from_db()
        self.assertEqual(self.row.state, "done")
        self.assertEqual(machine.meter, 104)
        self.assertEqual(Job.objects.get(pk=job).state, "signed")
        self.assertFalse(Slot.objects.filter(request=self.row, released=None).exists())
        self.assertEqual(Charge.objects.get(job_id=job).amount, Decimal("3000.00"))
        self.assertEqual(Wage.objects.get(job_id=job).amount, Decimal("600.00"))
        self.assertEqual(Event.objects.filter(token=token).count(), 1)
