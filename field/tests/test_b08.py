from datetime import date
from decimal import Decimal
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Sum
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from config.urls import urlpatterns as root_patterns
from desk.models import Event, Request
from desk.seed import seed_monsoon
from field.models import Fill, Job, Machine
from field.urls import urlpatterns as field_patterns

urlpatterns = [*root_patterns, *field_patterns]


@override_settings(
    ROOT_URLCONF=__name__,
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class FuelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_monsoon(date(2027, 6, 12), "synthetic")
        cls.operator = User.objects.get(username="operator01")
        from desk.tests.dispatch import assign_slots
        assign_slots()
        cls.machine = Machine.objects.create(resource_id=1, meter=100)
        Request.objects.filter(pk=41).update(state="running")
        cls.job = Job.objects.create(
            request_id=41, operator=cls.operator, machine=cls.machine,
            start=timezone.now(), initial=100,
        )

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.operator)
        self.client.get("/login/")
        self.token = str(uuid4())

    def refill(self, *, token=None, csrf=True, **changes):
        headers = {"Idempotency-Key": token or self.token}
        if csrf:
            headers["X-CSRFToken"] = self.client.cookies[settings.CSRF_COOKIE_NAME].value
        return self.client.post(
            f"/jobs/{self.job.pk}/fuel/",
            {"litres": "5.125", "cost": "300.00", **changes},
            content_type="application/json", headers=headers,
        )

    def test_two_identical_fills_count_once_each(self):
        second_token = str(uuid4())
        first = self.refill()
        second = self.refill(token=second_token)
        self.assertEqual((first.status_code, second.status_code), (200, 200))
        self.assertNotEqual(first.json()["id"], second.json()["id"])
        self.assertEqual(self.refill().json(), first.json())
        self.assertEqual(self.refill(token=second_token).json(), second.json())
        self.assertEqual(self.refill(cost="500.00").json()["code"], "duplicate_reference")
        fills = Fill.objects.filter(job=self.job, machine=self.machine)
        self.assertEqual(fills.count(), 2)
        self.assertEqual(fills.aggregate(litres=Sum("litres"), cost=Sum("cost")),
                         {"litres": Decimal("10.250"), "cost": Decimal("600.00")})
        self.assertEqual(Event.objects.filter(action="fuel").count(), 2)

    def test_invalid_requests_do_not_record_fuel(self):
        self.assertEqual(self.refill(csrf=False).status_code, 403)
        self.assertEqual(self.refill(litres="0").status_code, 422)
        self.assertEqual(self.refill(cost="300").status_code, 400)
        self.assertEqual(self.refill(machine=12).status_code, 400)
        self.client.force_login(User.objects.get(username="operator02"))
        self.assertEqual(self.refill().status_code, 404)
        self.assertFalse(Fill.objects.exists())
        self.assertFalse(Event.objects.filter(action="fuel").exists())

    def test_closed_job_blocks_new_fill_and_allows_exact_retry(self):
        original = self.refill()
        self.assertEqual(original.status_code, 200)
        Job.objects.filter(pk=self.job.pk).update(
            state="interrupted", end=timezone.now(), final=100,
        )
        self.assertEqual(self.refill(token=str(uuid4())).json()["code"], "already_closed")
        self.assertEqual(self.refill().json(), original.json())
        self.assertEqual(Fill.objects.count(), 1)

    def test_machine_assignment_removed(self):
        from desk.models import Slot
        Slot.objects.filter(request_id=41, resource_id=1).update(released=timezone.now())
        self.assertEqual(self.refill().status_code, 404)
        self.assertFalse(Fill.objects.exists())
