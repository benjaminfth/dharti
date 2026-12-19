from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from desk.models import Request, Resource
from desk.seed import seed_monsoon
from field.models import Fill, Job, Machine, Service
from ledger.models import Charge, Receipt, Wage
from ledger.owner_report import report


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class OwnerReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_monsoon(date(2027, 6, 12), "synthetic")
        booking = Request.objects.select_related("plot").get(pk=41)
        cls.machine = Machine.objects.create(resource=Resource.objects.get(code="T01"), meter=104)
        cls.now = timezone.make_aware(datetime(2027, 6, 12, 12))
        cls.charge_time = cls.now - timedelta(hours=2)
        job = Job.objects.create(request=booking, operator=User.objects.get(username="operator01"),
                                 machine=cls.machine, state="signed", start=cls.charge_time - timedelta(hours=4),
                                 end=cls.charge_time, assent=cls.charge_time, photo=b"fixture",
                                 initial=100, final=104, idle=1, acres=3)
        cls.charge = Charge.objects.create(request=booking, job=job, machine=cls.machine,
                                           village=booking.plot.village, quantity=3, rate=1000, amount=3000)
        Charge.objects.filter(pk=cls.charge.pk).update(created_at=cls.charge_time)
        receipt = Receipt.objects.create(charge=cls.charge, actor=User.objects.get(username="dispatcher"),
                                         method="cash", amount=1500)
        Receipt.objects.filter(pk=receipt.pk).update(created_at=cls.charge_time)
        for amount in (300, 200):
            fill = Fill.objects.create(job=job, machine=cls.machine, litres=1, cost=amount)
            Fill.objects.filter(pk=fill.pk).update(created_at=cls.charge_time)
        wage = Wage.objects.create(job=job, hours=4, rate=150, amount=600)
        Wage.objects.filter(pk=wage.pk).update(created_at=cls.charge_time)
        old = Request.objects.filter(service="tool").first()
        cls.old_charge = Charge.objects.create(request=old, job=None, machine=cls.machine,
                                               village=old.farmer.village, kind="tool_base",
                                               quantity=1, rate=200, amount=200)
        Charge.objects.filter(pk=cls.old_charge.pk).update(created_at=timezone.make_aware(datetime(2027, 5, 31, 23, 59)))

    def test_period_flow_and_opening_balance(self):
        for period in ("today", "week", "season"):
            params = {"period": period, **({"season": "2027"} if period == "season" else {})}
            data = report(params, self.now)
            self.assertEqual(data["totals"], {"billed": "3000.00", "receipts": "1500.00",
                                               "cost": "500.00", "wages": "600.00",
                                               "contribution": "1900.00"})
            tractor = next(row for row in data["items"] if row["code"] == "T01")
            self.assertEqual((tractor["busy"], tractor["billed"]), ("4.00", "3000.00"))
            self.assertTrue(any(row["code"] != "T01" and row["billed"] == "0.00"
                                for row in data["items"]))
            self.assertEqual(sum(Decimal(row["due"]) for row in data["villages"]), Decimal("1700.00"))

    def test_owner_export_scope_and_filters(self):
        client = Client()
        client.force_login(User.objects.get(username="dispatcher"))
        self.assertEqual(client.get("/api/owner/?period=today").status_code, 403)
        self.assertEqual(client.get("/export/?period=today").status_code, 403)
        client.force_login(User.objects.get(username="owner"))
        self.assertEqual(client.get("/owner/finances/?period=wrong").status_code, 400)
        self.assertEqual(client.get("/api/owner/?period=today").status_code, 200)
        page = client.get("/owner/finances/?period=today")
        self.assertEqual(page.status_code, 200)
        self.assertIn("owner_report", page.context["dashboard"])
        with patch("ledger.owner_report.report", side_effect=lambda params: report(params, self.now)):
            export = client.get("/export/?period=today")
        self.assertEqual(export.status_code, 200)
        self.assertIn("Period flow", export.content.decode())
        self.assertIn("Period total,,3000.00,1500.00,500.00,0.00,600.00,1900.00", export.content.decode())
        self.assertNotIn("phone", export.content.decode().lower())

    def test_service_cost_is_separate_fact(self):
        service = Service.objects.create(machine=self.machine, reading=104, cost=100,
                                         mechanic=User.objects.get(username="mechanic"))
        Service.objects.filter(pk=service.pk).update(created_at=self.charge_time)
        data = report({"period": "today"}, self.now)
        self.assertEqual(data["totals"]["cost"], "600.00")
        self.assertEqual(data["totals"]["contribution"], "1800.00")
