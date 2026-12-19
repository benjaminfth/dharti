from datetime import date, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import path
from django.utils import timezone

from config.urls import urlpatterns as root_patterns
from desk.models import Event, Request, Slot
from desk.seed import seed_monsoon

from field.models import Job, Machine
from field.views import start


def begin_for_test(booking, actor):
    # Stand-in for the desk-owned transition that will be passed to the view.
    booking.state = "running"
    booking.version += 1
    booking.save(update_fields=["state", "version"])


urlpatterns = [
    *root_patterns,
    path("requests/<int:id>/start/", start, {"begin": begin_for_test}),
]


@override_settings(
    ROOT_URLCONF=__name__,
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class StartTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_monsoon(date(2027, 6, 12), "synthetic")
        cls.operator = User.objects.get(username="operator01")
        cls.machine = Machine.objects.create(resource_id=1, meter=100)
        cls.now = timezone.make_aware(datetime(2027, 6, 12, 6))
        Request.objects.filter(pk=41).update(state="reserved", version=3)
        Slot.objects.bulk_create([
            Slot(request_id=41, resource_id=resource, reason="booking",
                 start=cls.now - timedelta(minutes=30), end=cls.now + timedelta(hours=4))
            for resource in [1, 12, 26]
        ])

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.operator)
        self.client.get("/login/")
        self.token = str(uuid4())

    def submit(self, *, payload=None, token=None, csrf=True, now=None):
        headers = {"Idempotency-Key": token or self.token}
        if csrf:
            headers["X-CSRFToken"] = self.client.cookies[settings.CSRF_COOKIE_NAME].value
        with patch("field.services.now", return_value=now or self.now):
            return self.client.post(
                "/requests/41/start/", payload or {"version": 3, "initial": "100"},
                content_type="application/json", headers=headers,
            )

    def test_start_replay_and_second_intent(self):
        response = self.submit()
        self.assertEqual(response.status_code, 200)
        job = Job.objects.get(request_id=41)
        self.assertEqual((job.operator_id, job.machine_id, job.attachment_id),
                         (self.operator.pk, self.machine.pk, 12))
        self.assertEqual(job.initial, 100)
        self.assertEqual(Request.objects.get(pk=41).state, "running")
        self.assertEqual(self.submit().json(), response.json())
        changed = self.submit(payload={"version": 3, "initial": "101"})
        self.assertEqual(changed.json()["code"], "duplicate_reference")
        self.assertEqual(self.submit(token=str(uuid4())).status_code, 409)
        self.assertEqual(Event.objects.filter(action="start").count(), 1)
        self.assertEqual(Job.objects.count(), 1)

    def test_other_operator_and_missing_csrf(self):
        self.assertEqual(self.submit(csrf=False).status_code, 403)
        self.client.force_login(User.objects.get(username="operator02"))
        self.assertEqual(self.submit().status_code, 404)
        self.assertFalse(Job.objects.exists())
        self.assertFalse(Event.objects.filter(action="start").exists())

    def test_invalid_meter_stale_version_and_window(self):
        self.assertEqual(self.submit(payload={"version": 3, "initial": "99"}).status_code, 422)
        stale = self.submit(payload={"version": 2, "initial": "100"})
        self.assertEqual(stale.json()["code"], "stale_version")
        self.assertEqual(self.submit(now=self.now - timedelta(minutes=1)).status_code, 409)
        self.assertEqual(self.submit(now=self.now + timedelta(hours=4)).status_code, 409)
        self.assertFalse(Job.objects.exists())

    def test_unavailable_machine(self):
        Machine.objects.filter(pk=self.machine.pk).update(down=True)
        self.assertEqual(self.submit().status_code, 409)
        self.assertFalse(Job.objects.exists())

    def test_job_failure_rolls_back_desk_transition(self):
        with patch("field.services.Job.objects.create", side_effect=RuntimeError("test failure")):
            with self.assertRaisesMessage(RuntimeError, "test failure"):
                self.submit()
        booking = Request.objects.get(pk=41)
        self.assertEqual((booking.state, booking.version), ("reserved", 3))
        self.assertFalse(Event.objects.filter(action="start").exists())
