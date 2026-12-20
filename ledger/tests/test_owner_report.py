"""Automated tests for the Owner Finance Overview dashboard, API, and CSV export."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.utils import timezone

from desk.models import Business, EquipmentType, Farmer, Gate, Plot, Request, Resource, Village
from field.models import Fill, Job, Loan, Machine, Service
from ledger.models import Charge, Receipt, Wage
from ledger.owner_report import report


class OwnerFinanceDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Gate.objects.get_or_create(pk=1, defaults={"label": "main"})
        Business.objects.get_or_create(pk=1, defaults={"name": "Dharti Agri Rentals", "phone": "+919876543210"})
        g_owner, _ = Group.objects.get_or_create(name="O")
        g_disp, _ = Group.objects.get_or_create(name="D")
        g_op, _ = Group.objects.get_or_create(name="F")
        g_farmer, _ = Group.objects.get_or_create(name="Farmer")

        cls.owner = User.objects.create_user("own_fin_o", password="pw")
        cls.owner.groups.add(g_owner)
        cls.disp = User.objects.create_user("own_fin_d", password="pw")
        cls.disp.groups.add(g_disp)
        cls.op = User.objects.create_user("own_fin_f", password="pw")
        cls.op.groups.add(g_op)
        cls.f_user = User.objects.create_user("own_fin_farmer", password="pw")
        cls.f_user.groups.add(g_farmer)

        cls.village = Village.objects.create(name="Simrol", district="Indore")
        cls.farmer = Farmer.objects.create(
            user=cls.f_user, name="Ram", phone="+919811111111", village=cls.village
        )
        cls.plot = Plot.objects.create(
            farmer=cls.farmer, village=cls.village, label="North",
            original=Decimal("3.00"), unit="acre", factor=Decimal("1.000000"), acres=Decimal("3.00"),
        )
        et_tr, _ = EquipmentType.objects.get_or_create(
            code="tractor", defaults={"name": "Tractor", "behavior": "tractor", "position": 10}
        )
        et_tool, _ = EquipmentType.objects.get_or_create(
            code="tool", defaults={"name": "Small Tool", "behavior": "tool", "position": 60}
        )
        cls.res_tr = Resource.objects.create(code="TR-01", kind="tractor", equipment_type=et_tr, active=True)
        cls.m_tr = Machine.objects.create(resource=cls.res_tr, meter=Decimal("100.00"))
        cls.res_tool = Resource.objects.create(code="SPR-01", kind="tool", equipment_type=et_tool, active=True)
        cls.m_tool = Machine.objects.create(resource=cls.res_tool, meter=Decimal("0.00"))

        now = timezone.now()
        cls.req1 = Request.objects.create(
            farmer=cls.farmer, plot=cls.plot, phone=cls.farmer.phone, channel="call",
            service="rotavator", crop="wheat", desired=now, latest=now + timedelta(hours=4),
            duration=120, travel=30, rate=Decimal("1000.00"), state="done",
        )
        cls.job1 = Job.objects.create(
            request=cls.req1, machine=cls.m_tr, operator=cls.op,
            start=now - timedelta(hours=3), end=now - timedelta(hours=1),
            initial=Decimal("100.00"), final=Decimal("102.00"),
            acres=Decimal("3.00"), assent=now, photo=b"x", state="signed",
        )
        cls.charge1 = Charge.objects.create(
            request=cls.req1, job=cls.job1, machine=cls.m_tr, village=cls.village,
            kind="work", quantity=Decimal("2.00"), unit="hours",
            rate=Decimal("1000.00"), amount=Decimal("2000.00"),
        )
        Receipt.objects.create(
            charge=cls.charge1, amount=Decimal("1200.00"), method="upi", reference="UPI-1", actor=cls.disp
        )
        Fill.objects.create(job=cls.job1, machine=cls.m_tr, litres=Decimal("5.00"), cost=Decimal("450.00"))
        Service.objects.create(machine=cls.m_tr, reading=Decimal("102.00"), cost=Decimal("250.00"), mechanic=cls.disp)
        Wage.objects.create(job=cls.job1, hours=Decimal("2.00"), rate=Decimal("150.00"), amount=Decimal("300.00"))

        cls.req2 = Request.objects.create(
            farmer=cls.farmer, phone=cls.farmer.phone, channel="call",
            service="tool", tool_type="SPR", desired=now, latest=now + timedelta(days=2),
            duration=1440, travel=0, rate=Decimal("300.00"), state="done",
        )
        today = timezone.localdate(now)
        Loan.objects.create(
            request=cls.req2, machine=cls.m_tool, issued=today, due=today + timedelta(days=2),
            out_condition="Good", deposit=Decimal("1000.00"),
        )

    def test_permissions_and_endpoints(self):
        for user in (self.disp, self.op, self.f_user):
            self.client.force_login(user)
            self.assertIn(self.client.get("/owner/finances/").status_code, (302, 403))
            self.assertIn(self.client.get("/api/owner/").status_code, (302, 403))
            self.assertIn(self.client.get("/export/").status_code, (302, 403))

        self.client.force_login(self.owner)
        res = self.client.get("/owner/finances/?period=month")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Finance Overview")

        today = timezone.localdate()
        res_custom = self.client.get(f"/owner/finances/?period=custom&from={today.isoformat()}&to={today.isoformat()}")
        self.assertEqual(res_custom.status_code, 200)

        api_res = self.client.get("/api/owner/?period=today")
        self.assertEqual(api_res.status_code, 200)
        self.assertIn("items", api_res.json())

        csv_res = self.client.get("/export/?period=month")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("text/csv", csv_res["Content-Type"])
        self.assertIn("TR-01", csv_res.content.decode("utf-8"))

    def test_financial_calculations_and_obligations(self):
        data = report({"period": "month"})
        self.assertEqual(data["kpis"]["billed"], "2000.00")
        self.assertEqual(data["kpis"]["receipts"], "1200.00")
        self.assertEqual(data["kpis"]["fuel"], "450.00")
        self.assertEqual(data["kpis"]["service"], "250.00")
        self.assertEqual(data["kpis"]["cost"], "700.00")
        self.assertEqual(data["kpis"]["wages"], "300.00")
        # 2000 - (450 + 250) - 300 = 1000.00
        self.assertEqual(data["kpis"]["contribution"], "1000.00")
        self.assertEqual(data["kpis"]["margin_pct"], "50.00")
        self.assertEqual(data["kpis"]["outstanding"], "800.00")

        # Obligations: 1 unpaid wage (300.00) + 1 open tool deposit (1000.00)
        self.assertEqual(data["obligations"]["unpaid_wages_count"], 1)
        self.assertEqual(data["obligations"]["unpaid_wages_total"], "300.00")
        self.assertEqual(data["obligations"]["pending_deposits_count"], 1)
        self.assertEqual(data["obligations"]["pending_deposits_total"], "1000.00")
        self.assertFalse(data["obligations"]["emi_available"])
        self.assertFalse(data["obligations"]["subsidy_available"])

        # Village receivables match Digital Khata
        self.assertEqual(len(data["village_receivables"]), 1)
        self.assertEqual(data["village_receivables"][0]["name"], "Simrol")
        self.assertEqual(data["village_receivables"][0]["outstanding"], "800.00")

        # Recent activity populated
        self.assertGreaterEqual(len(data["recent_activity"]), 4)
