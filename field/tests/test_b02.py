from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from io import BytesIO

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from PIL import Image

from desk.models import Request, Slot
from desk.seed import seed_monsoon
from shared.errors import Problem

from field.forms import FinishForm, QuoteForm, StartForm
from field.models import Job, Machine
from field.queries import work_context


def photo_bytes():
    output = BytesIO()
    Image.new("RGB", (8, 8)).save(output, format="PNG")
    return output.getvalue()


class ReadingTests(SimpleTestCase):
    readings = {"final": "104", "idle": "1", "acres": "3"}

    def finish(self, raw, **changes):
        return FinishForm(
            {**self.readings, "assent": "true", **changes}, initial=Decimal("100"),
            files={"photo": SimpleUploadedFile("field.png", raw)},
        )

    def test_meter_and_measurements(self):
        with self.assertRaises(Problem):
            StartForm({"version": 3, "initial": "99"}, meter=100).validated()
        for key, value in [("final", "99"), ("final", "100"), ("idle", "4"),
                           ("idle", "5"), ("idle", "-1"), ("acres", "0")]:
            with self.subTest(key=key, value=value), self.assertRaises(Problem):
                QuoteForm({**self.readings, key: value}, initial=100).validated()

    def test_missing_evidence_and_client_pricing(self):
        with self.assertRaises(Problem) as missing:
            FinishForm({**self.readings, "assent": "true"}, initial=100).validated()
        self.assertIn("photo", missing.exception.data["fields"])
        with self.assertRaises(Problem) as forged:
            self.finish(photo_bytes(), amount="1.00").validated()
        self.assertEqual(forged.exception.status, 400)

    def test_evidence(self):
        raw = photo_bytes()
        form = self.finish(raw)
        clean = form.validated()
        self.assertEqual(form.photo_digest, sha256(raw).hexdigest())
        self.assertEqual(Image.open(BytesIO(clean["photo"])).format, "JPEG")
        self.assertEqual(clean["final"], Decimal("104"))
        for assent in [None, "false", "yes"]:
            with self.assertRaises(Problem):
                self.finish(raw, assent=assent).validated()
        for payload, status in [(b"<html>", 415), (b"x" * 5242881, 413)]:
            with self.assertRaises(Problem) as error:
                self.finish(payload).validated()
            self.assertEqual(error.exception.status, status)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class WorkTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.day = date(2027, 6, 12)
        seed_monsoon(cls.day, "synthetic")
        cls.operator = User.objects.get(username="operator01")
        cls.other = User.objects.get(username="operator02")
        cls.machine = Machine.objects.create(resource_id=1, meter=100)
        cls.start = timezone.make_aware(datetime(2027, 6, 12, 6))
        Request.objects.filter(pk=41).update(state="reserved", version=3)
        for resource in [1, 12, 26]:
            Slot.objects.create(request_id=41, resource_id=resource, reason="booking",
                                start=cls.start - timedelta(minutes=30),
                                end=cls.start + timedelta(hours=4))

    def test_scope_and_local_day(self):
        context = work_context(self.operator, self.day)
        self.assertEqual(context["items"], [
            {"request": 41, "version": 3, "machine": self.machine.pk, "code": "T01",
             "village": "Simrol", "start": self.start.isoformat(),
             "state": "reserved", "meter": "100.000000"}
        ])
        self.assertEqual(work_context(self.other, self.day)["items"], [])
        Slot.objects.filter(request_id=41).update(start=self.start - timedelta(minutes=370))
        self.assertEqual(len(work_context(self.operator, self.day)["items"]), 1)
        Slot.objects.filter(resource_id=26).update(released=self.start)
        self.assertEqual(work_context(self.operator, self.day)["items"], [])

    def test_mobile_assignment_read(self):
        self.client.force_login(self.operator)
        result = self.client.get("/api/work/", {"day": self.day}).json()
        self.assertEqual(set(result), {"items", "page", "has_more"})
        self.assertEqual(result["items"][0]["request"], 41)
        self.assertEqual(self.client.get("/api/work/?page=0").status_code, 400)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get("/api/work/", {"day": self.day}).json()["items"], [])

    def test_role_scope(self):
        with self.assertRaises(Problem) as denied:
            work_context(User.objects.get(username="mechanic"), self.day)
        self.assertEqual(denied.exception.status, 403)
        owner = User.objects.get(username="owner")
        self.assertEqual(work_context(owner, self.day)["items"][0]["request"], 41)

    def test_active_job_and_duplicate_guard(self):
        Request.objects.filter(pk=41).update(state="running")
        values = dict(request_id=41, operator=self.operator, machine=self.machine,
                      start=self.start, initial=100)
        job = Job.objects.create(**values)
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get("/work/").context["active_job"]["job"], job.pk)
        self.client.force_login(self.other)
        self.assertIsNone(self.client.get("/work/").context["active_job"])
        self.assertEqual(work_context(self.operator, self.day)["active"]["job"], job.pk)
        self.assertIsNone(work_context(self.other, self.day)["active"])
        with self.assertRaises(IntegrityError), transaction.atomic():
            Job.objects.create(**values)
