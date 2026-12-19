from datetime import date
from decimal import Decimal
from uuid import uuid4

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from desk.models import Request
from desk.seed import seed_monsoon
from field.models import Job, Machine
from ledger.models import Attempt, Charge, Receipt


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class CollectionsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_monsoon(date(2027, 6, 12), "synthetic")
        cls.operator = User.objects.get(username="operator01")
        cls.desk = User.objects.get(username="dispatcher")
        booking = Request.objects.select_related("plot").get(pk=41)
        machine = Machine.objects.create(resource_id=1, meter=104)
        now = timezone.now()
        booking.state = "done"
        booking.save(update_fields=["state"])
        job = Job.objects.create(request=booking, operator=cls.operator, machine=machine,
                                 state="signed", start=now, end=now, assent=now, photo=b"fixture",
                                 initial=100, final=104, idle=1, acres=3)
        cls.charge = Charge.objects.create(request=booking, job=job, machine=machine,
                                           village_id=booking.plot.village_id, quantity=3,
                                           rate=1000, amount=3000)

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.operator)
        self.client.get("/login/")

    def pay(self, data, token=None, csrf=True):
        headers = {"Idempotency-Key": str(token or uuid4())}
        if csrf:
            headers["X-CSRFToken"] = self.client.cookies["csrftoken"].value
        return self.client.post(f"/charges/{self.charge.pk}/pay/", data,
                                content_type="application/json", headers=headers)

    def test_cash_scope_replay_and_farmer_bill(self):
        cash = {"amount": "1000.00", "method": "cash"}
        token = uuid4()
        self.assertEqual(self.pay(cash, csrf=False).status_code, 403)
        self.assertEqual(self.pay({"amount": "1000.00", "method": "upi", "reference": "DEMO-UPI"}).status_code, 403)
        self.client.force_login(User.objects.get(username="operator02"))
        self.assertEqual(self.client.get("/api/collections/").json()["items"], [])
        self.assertEqual(self.pay(cash).status_code, 404)
        self.client.force_login(self.operator)
        response = self.pay(cash, token)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.pay(cash, token).json(), response.json())
        self.assertEqual(Receipt.objects.count(), 1)
        self.assertEqual(self.client.get("/api/collections/").json()["items"][0]["due"], "2000.00")
        farmer = self.charge.request.farmer_id
        path = f"/api/farmers/{farmer}/bill/"
        self.assertEqual(self.client.get(path).status_code, 403)
        self.client.force_login(self.desk)
        self.assertEqual(self.client.get(path).json()["items"][0]["due"], "2000.00")
        self.assertEqual(self.client.get("/api/bills/").json()["items"][0]["due"], "2000.00")

    def test_duplicate_upi_overpayment_and_uncertain_attempt(self):
        self.client.force_login(self.desk)
        upi = {"amount": "1000.00", "method": "upi", "reference": "UPI-B20-1"}
        self.assertEqual(self.pay(upi).status_code, 200)
        self.assertEqual(self.pay(upi).json()["code"], "duplicate_reference")
        self.assertEqual(self.pay({"amount": "2000.01", "method": "cash"}).status_code, 422)
        Attempt.objects.create(charge=self.charge, actor=self.desk, amount=Decimal("100"),
                               state="review")
        self.assertEqual(self.pay({"amount": "100.00", "method": "cash"}).json()["code"], "payment_review")
        self.assertEqual(Receipt.objects.count(), 1)
