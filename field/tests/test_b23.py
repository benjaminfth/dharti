from datetime import date
from decimal import Decimal
from uuid import uuid4

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from desk.models import Gate, Request
from desk.seed import seed_monsoon
from field.models import Job, Machine
from ledger.models import Wage


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class WageSettlementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_monsoon(date(2027, 6, 12), "synthetic")
        Gate.objects.get_or_create(pk=1, defaults={"label": "gate"})
        booking = Request.objects.get(pk=41)
        machine = Machine.objects.create(resource_id=1, meter=104)
        now = timezone.now()
        visit = Job.objects.create(request=booking, operator=User.objects.get(username="operator01"),
                                   machine=machine, state="signed", start=now, end=now,
                                   assent=now, photo=b"fixture", initial=100, final=104, idle=1, acres=3)
        cls.wage = Wage.objects.create(job=visit, hours=Decimal("4"), rate=Decimal("150.00"),
                                       amount=Decimal("600.00"))

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(User.objects.get(username="owner"))
        self.client.get("/login/")

    def pay(self, key=None, csrf=True):
        headers = {"Idempotency-Key": str(key or uuid4())}
        if csrf:
            headers["X-CSRFToken"] = self.client.cookies["csrftoken"].value
        return self.client.post(f"/wages/{self.wage.pk}/pay/", {},
                                content_type="application/json", headers=headers)

    def test_owner_only_once_with_replay(self):
        self.assertEqual(self.pay(csrf=False).status_code, 403)
        self.client.force_login(User.objects.get(username="dispatcher"))
        self.assertEqual(self.pay().status_code, 403)
        self.client.force_login(User.objects.get(username="owner"))
        key = uuid4()
        first = self.pay(key)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(self.pay(key).json(), first.json())
        self.assertEqual(self.pay().status_code, 409)
        self.wage.refresh_from_db()
        self.assertIsNotNone(self.wage.paid)
        self.assertEqual((self.wage.hours, self.wage.amount), (Decimal("4"), Decimal("600.00")))
