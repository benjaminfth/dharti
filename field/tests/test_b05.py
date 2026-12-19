from datetime import date
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import path
from django.utils import timezone
from PIL import Image

from config.urls import urlpatterns as root_patterns
from desk.models import Event, Request
from desk.seed import seed_monsoon

from field.models import Job, Machine
from field.views import finish


def complete_for_test(booking):
    booking.state = "done"
    booking.version += 1
    booking.save(update_fields=["state", "version"])


def record_post_for_test(visit):
    # A database write stands in for B19 to exercise commit and rollback.
    Event.objects.create(
        actor=visit.operator, token=uuid4(), digest="test", action="test_post",
        subject=f"job:{visit.pk}", result={"state": visit.state},
    )


def post_for_test(visit):
    record_post_for_test(visit)


urlpatterns = [
    path("jobs/<int:id>/finish/", finish,
         {"complete": complete_for_test, "post_work": post_for_test}),
    *root_patterns,
]


@override_settings(
    ROOT_URLCONF=__name__,
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class FinishTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_monsoon(date(2027, 6, 12), "synthetic")
        cls.operator = User.objects.get(username="operator01")
        from desk.tests.dispatch import assign_slots
        assign_slots()
        cls.machine = Machine.objects.create(resource_id=1, meter=100)
        Request.objects.filter(pk=41).update(state="running")
        cls.visit = Job.objects.create(
            request_id=41, operator=cls.operator, machine=cls.machine,
            start=timezone.now(), initial=100,
        )

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.operator)
        self.client.get("/login/")
        self.token = str(uuid4())

    def submit(self, *, color="green", token=None, csrf=True, **changes):
        headers = {"Idempotency-Key": token or self.token}
        if csrf:
            headers["X-CSRFToken"] = self.client.cookies[settings.CSRF_COOKIE_NAME].value
        image = BytesIO()
        Image.new("RGB", (8, 8), color=color).save(image, format="PNG")
        payload = {
            "final": "104", "idle": "1", "acres": "3", "assent": "true",
            "photo": SimpleUploadedFile("field.png", image.getvalue(), "image/png"),
            **changes,
        }
        return self.client.post(f"/jobs/{self.visit.pk}/finish/", payload, headers=headers)

    def test_sign_and_replay(self):
        response = self.submit()
        self.assertEqual(response.status_code, 200)
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.state, "signed")
        self.assertEqual(self.visit.assent, self.visit.end)
        self.assertEqual(self.visit.final - self.visit.initial - self.visit.idle, 3)
        with Image.open(BytesIO(self.visit.photo)) as photo:
            self.assertEqual(photo.format, "JPEG")
        self.assertEqual(self.visit.machine.meter, 104)
        self.assertEqual(self.visit.request.state, "done")
        self.assertEqual(self.submit().json(), response.json())
        self.assertEqual(self.submit(color="red").json()["code"], "duplicate_reference")
        self.assertEqual(self.submit(token=str(uuid4())).json()["code"], "already_closed")
        self.assertEqual(Event.objects.filter(action="test_post").count(), 1)
        self.assertEqual(Event.objects.filter(action="finish").count(), 1)

    def test_post_failure_rolls_back_and_same_key_can_retry(self):
        write_post = record_post_for_test

        def fail_after_write(visit):
            write_post(visit)
            raise RuntimeError("posting failed")

        with patch("field.tests.test_b05.record_post_for_test", side_effect=fail_after_write):
            with self.assertRaisesMessage(RuntimeError, "posting failed"):
                self.submit()
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.state, "running")
        self.assertIsNone(self.visit.photo)
        self.assertIsNone(self.visit.assent)
        self.assertEqual(self.visit.request.state, "running")
        self.assertEqual(self.visit.machine.meter, 100)
        self.assertFalse(Event.objects.filter(action__in=["test_post", "finish"]).exists())
        self.assertEqual(self.submit().status_code, 200)

    def test_permission_and_evidence_failures(self):
        self.assertEqual(self.submit(csrf=False).status_code, 403)
        self.assertEqual(self.submit(assent="false").status_code, 422)
        self.assertEqual(self.submit(final="100").status_code, 422)
        self.assertEqual(self.submit(idle="4").status_code, 422)
        self.client.force_login(User.objects.get(username="operator02"))
        self.assertEqual(self.submit().status_code, 404)
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.state, "running")
        self.assertIsNone(self.visit.photo)
        self.assertFalse(Event.objects.filter(action__in=["test_post", "finish"]).exists())
