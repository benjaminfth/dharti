from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from desk.models import Notice, Slot
from field.models import Job, Machine
from .dispatch import DispatchCase


class BookingTests(DispatchCase):
    @patch("ledger.models.Charge.objects.create")
    def test_work_and_posting_failure(self, post):
        from shared.errors import Problem
        post.side_effect = Problem(503, "unavailable", "Posting unavailable.")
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
        photo = BytesIO()
        Image.new("RGB", (8, 8)).save(photo, format="PNG")
        result = self.client.post(f"/jobs/{job}/finish/", {
            "final": "104", "idle": "1", "acres": "3", "assent": "true",
            "photo": SimpleUploadedFile("test.png", photo.getvalue(), "image/png"),
        }, headers={"Idempotency-Key": str(uuid4())})
        self.assertEqual(result.status_code, 503)
        self.row.refresh_from_db()
        machine.refresh_from_db()
        self.assertEqual(machine.meter, 100)
        self.assertEqual(self.row.state, "running")
        self.assertEqual(Job.objects.get().state, "running")
        self.assertEqual(Slot.objects.filter(request=self.row, released=None).count(), 3)
