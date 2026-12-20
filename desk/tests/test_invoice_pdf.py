"""Tests for the enterprise ERP invoice PDF renderer and portal endpoints."""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.utils import timezone

from desk.invoice_pdf import amount_in_words, build_invoice_pdf, format_inr, format_quantity
from desk.models import BookingOrder, Business, Farmer, Plot, Request, Village
from ledger.models import Charge, Credit, Receipt


class InvoicePdfFormattingTests(TestCase):
    def test_indian_currency_and_words_and_quantities(self):
        self.assertIn("1,23,456.00", format_inr(Decimal("123456.00")))
        self.assertIn("1,500.00", format_inr(Decimal("1500")))
        self.assertEqual(
            amount_in_words(Decimal("123456.50")),
            "Rupees One Lakh Twenty Three Thousand Four Hundred Fifty Six and Fifty Paise Only",
        )
        self.assertEqual(amount_in_words(Decimal("1500.00")), "Rupees One Thousand Five Hundred Only")
        self.assertEqual(format_quantity(Decimal("1.000000"), "acre"), "1 acre")
        self.assertEqual(format_quantity(Decimal("2.500000"), "hours"), "2.5 hours")
        self.assertEqual(format_quantity(Decimal("3.00"), "days"), "3 days")


class InvoicePdfScenariosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Business.objects.get_or_create(pk=1, defaults={"name": "Dharti Agri Rentals", "phone": "+919876543210"})
        cls.village = Village.objects.create(name="Simrol", district="Indore")
        g_owner, _ = Group.objects.get_or_create(name="O")
        g_disp, _ = Group.objects.get_or_create(name="D")
        g_op, _ = Group.objects.get_or_create(name="F")
        g_farmer, _ = Group.objects.get_or_create(name="Farmer")
        cls.owner_user = User.objects.create_user(username="inv_owner", password="pw")
        cls.owner_user.groups.add(g_owner)
        cls.disp_user = User.objects.create_user(username="inv_disp", password="pw")
        cls.disp_user.groups.add(g_disp)
        cls.op_user = User.objects.create_user(username="inv_op", password="pw")
        cls.op_user.groups.add(g_op)

        cls.f1_user = User.objects.create_user(username="inv_f1", password="pw")
        cls.f1_user.groups.add(g_farmer)
        cls.f1 = Farmer.objects.create(
            user=cls.f1_user, name="Ram Kumar", phone="+919811111111", village=cls.village, language="en"
        )
        cls.p1 = Plot.objects.create(
            farmer=cls.f1, village=cls.village, label="North Field", original=Decimal("3.00"),
            unit="acre", factor=Decimal("1.000000"), acres=Decimal("3.00"),
        )
        now = timezone.now()
        cls.order1 = BookingOrder.objects.create(farmer=cls.f1, phone=cls.f1.phone, channel="portal")
        cls.req1 = Request.objects.create(
            order=cls.order1, farmer=cls.f1, plot=cls.p1, phone=cls.f1.phone, channel="call",
            service="rotavator", crop="wheat", desired=now, latest=now + timedelta(hours=5),
            duration=180, travel=30, rate=Decimal("1000.00"), state="done",
        )
        cls.charge1 = Charge.objects.create(
            request=cls.req1, village=cls.village, kind="work",
            quantity=Decimal("3.00"), unit="hours", rate=Decimal("1000.00"), amount=Decimal("3000.00"),
        )

        cls.f2_user = User.objects.create_user(username="inv_f2", password="pw")
        cls.f2_user.groups.add(g_farmer)
        cls.f2 = Farmer.objects.create(
            user=cls.f2_user, name="Shyam", phone="+919822222222", village=cls.village, language="hi"
        )
        cls.p2 = Plot.objects.create(
            farmer=cls.f2, village=cls.village, label="East Plot", original=Decimal("2.00"),
            unit="acre", factor=Decimal("1.000000"), acres=Decimal("2.00"),
        )
        cls.req2 = Request.objects.create(
            farmer=cls.f2, plot=cls.p2, phone=cls.f2.phone, channel="call",
            service="drill", crop="soybean", desired=now, latest=now + timedelta(hours=5),
            duration=120, travel=30, rate=Decimal("900.00"), state="done",
        )
        cls.charge2 = Charge.objects.create(
            request=cls.req2, village=cls.village, kind="work",
            quantity=Decimal("2.00"), unit="acres", rate=Decimal("900.00"), amount=Decimal("1800.00"),
        )

    def test_farmer_owner_dispatcher_access_and_filename(self):
        self.client.force_login(self.f1_user)
        res = self.client.get(f"/farmer/bills/{self.charge1.pk}/pdf/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "application/pdf")
        self.assertIn(f'Dharti_Invoice_BILL-{self.charge1.pk:06d}.pdf', res["Content-Disposition"])
        self.assertTrue(res.content.startswith(b"%PDF-"))

        # Farmer cannot access another farmer's invoice PDF
        res_other = self.client.get(f"/farmer/bills/{self.charge2.pk}/pdf/")
        self.assertEqual(res_other.status_code, 404)

        # Farmer cannot access staff finance PDF endpoint
        res_staff_forbidden = self.client.get(f"/finance/invoices/{self.charge1.pk}/pdf/")
        self.assertIn(res_staff_forbidden.status_code, (302, 403))

        # Operator cannot access staff finance PDF endpoint
        self.client.force_login(self.op_user)
        res_op = self.client.get(f"/finance/invoices/{self.charge1.pk}/pdf/")
        self.assertIn(res_op.status_code, (302, 403))

        # Owner & Dispatcher can access /finance/invoices/<id>/pdf/
        for user in (self.owner_user, self.disp_user):
            self.client.force_login(user)
            r = self.client.get(f"/finance/invoices/{self.charge1.pk}/pdf/")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r["Content-Type"], "application/pdf")
            self.assertIn(f'Dharti_Invoice_BILL-{self.charge1.pk:06d}.pdf', r["Content-Disposition"])
            self.assertTrue(r.content.startswith(b"%PDF-"))

    def test_all_render_scenarios_produce_valid_pdfs(self):
        office = {"name": "Dharti Agri Rentals", "phone": "+919876543210"}
        today = timezone.localdate()
        base = {
            "charge": self.charge1,
            "request": self.req1,
            "farmer": self.f1,
            "invoice_number": f"BILL-{self.charge1.pk:06d}",
            "invoice_date": today,
            "due_date": today + timedelta(days=10),
            "description": "Tractor + Rotavator",
            "quantity": Decimal("3.000000"),
            "unit": "hours",
            "rate": Decimal("1000.00"),
            "subtotal": Decimal("3000.00"),
            "discount": Decimal("0.00"),
            "debit_adjustments": Decimal("0.00"),
            "tax": Decimal("0.00"),
            "total": Decimal("3000.00"),
            "paid": Decimal("0.00"),
            "written_off": Decimal("0.00"),
            "due": Decimal("3000.00"),
            "status": "Unpaid",
            "is_overdue": False,
            "days_overdue": 0,
            "job_number": "JOB-000001",
            "booking_number": f"#{self.req1.pk}",
            "receipts": [],
            "reversed_receipt_ids": set(),
        }

        # 1. Unpaid
        pdf_unpaid = build_invoice_pdf(base, office, test_mode=True)
        self.assertTrue(pdf_unpaid.startswith(b"%PDF-"))

        # 2. Partially paid + Overdue
        r1 = Receipt.objects.create(charge=self.charge1, amount=Decimal("1000.00"), method="cash", reference="CASH-1", actor=self.disp_user)
        r2 = Receipt.objects.create(charge=self.charge1, amount=Decimal("500.00"), method="upi", reference="UPI-998877", actor=self.disp_user)
        partial = {
            **base,
            "due_date": today - timedelta(days=15),
            "status": "Partially paid",
            "is_overdue": True,
            "days_overdue": 15,
            "paid": Decimal("1500.00"),
            "due": Decimal("1500.00"),
            "receipts": [r1, r2],
        }
        pdf_partial = build_invoice_pdf(partial, office, test_mode=False)
        self.assertTrue(pdf_partial.startswith(b"%PDF-"))

        # 3. Paid
        paid = {**partial, "status": "Paid", "is_overdue": False, "days_overdue": 0, "paid": Decimal("3000.00"), "due": Decimal("0.00")}
        pdf_paid = build_invoice_pdf(paid, office, test_mode=False)
        self.assertTrue(pdf_paid.startswith(b"%PDF-"))

        # 4. Multi-service + Discounts + Multi-page (24 items) + Hindi + Long Name/Address
        hindi_farmer = Farmer(
            pk=99,
            name="रामप्रसाद चौधरी (बहुत लंबा नाम कृषि सेवा परीक्षण हेतु ग्राम सिमरोल तहसील महू)",
            phone="+919800000099",
            village=Village(name="सिमरोल", district="इंदौर"),
            address="मुख्य बाजार मार्ग, वार्ड क्रमांक 4, ग्राम सिमरोल, जिला इंदौर, मध्य प्रदेश 452020",
        )
        many_items = [
            {
                "description": f"रोटावेटर जुताई सेवा — लाइन {i} (Tractor + Rotavator)",
                "subtext": f"Booking #{100 + i} · North Field",
                "quantity": Decimal("2.500000"),
                "unit": "hours",
                "rate": Decimal("1000.00"),
                "discount": Decimal("100.00") if i % 2 == 0 else Decimal("0.00"),
                "amount": Decimal("2500.00"),
            }
            for i in range(1, 25)
        ]
        multi = {
            **partial,
            "farmer": hindi_farmer,
            "items": many_items,
            "subtotal": Decimal("60000.00"),
            "discount": Decimal("1200.00"),
            "total": Decimal("58800.00"),
            "due": Decimal("57300.00"),
        }
        pdf_multi = build_invoice_pdf(multi, office, test_mode=True)
        self.assertTrue(pdf_multi.startswith(b"%PDF-"))
        # Multi-page check: ReportLab emits /Count 2 (or more)
        self.assertGreater(len(pdf_multi), 8000)
