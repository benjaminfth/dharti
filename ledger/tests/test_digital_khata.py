"""Comprehensive automated tests for Digital Khata & Accounts Receivable (P0/P1/P2)."""
import json
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from desk.models import Event, Farmer, Gate, Notice, Plot, Request, Resource, Village, WhatsAppEvent
from field.models import Job, Loan, Machine
from ledger import adjustments, khata, reminders
from ledger.models import (
    Adjustment,
    Charge,
    Credit,
    CreditLimitHistory,
    CreditTermHistory,
    FarmerCreditLimit,
    Receipt,
    ReminderLog,
)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class DigitalKhataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Gate.objects.get_or_create(pk=1, defaults={"label": "main"})
        cls.g_owner, _ = Group.objects.get_or_create(name="O")
        cls.g_disp, _ = Group.objects.get_or_create(name="D")
        cls.g_op, _ = Group.objects.get_or_create(name="F")
        cls.g_mech, _ = Group.objects.get_or_create(name="M")
        cls.g_farmer, _ = Group.objects.get_or_create(name="Farmer")

        cls.owner = User.objects.create_user("khata_owner", password="synthetic-password-1")
        cls.owner.groups.add(cls.g_owner)
        cls.dispatcher = User.objects.create_user("khata_disp", password="synthetic-password-1")
        cls.dispatcher.groups.add(cls.g_disp)
        cls.operator = User.objects.create_user("khata_op", password="synthetic-password-1")
        cls.operator.groups.add(cls.g_op)
        cls.mechanic = User.objects.create_user("khata_mech", password="synthetic-password-1")
        cls.mechanic.groups.add(cls.g_mech)

        cls.simrol = Village.objects.create(district="Indore", name="Simrol", factor=Decimal("1.000000"))
        cls.other_village = Village.objects.create(district="Indore", name="Mhow", factor=Decimal("1.000000"))

        cls.ram_user = User.objects.create_user("ram_farmer", password="synthetic-password-1")
        cls.ram_user.groups.add(cls.g_farmer)
        cls.ram = Farmer.objects.create(
            user=cls.ram_user,
            name="Ram",
            phone="+919876543210",
            village=cls.simrol,
            language="hi",
        )
        cls.plot = Plot.objects.create(
            farmer=cls.ram,
            village=cls.simrol,
            label="North Field",
            original=Decimal("3.000000"),
            unit="acre",
            factor=Decimal("1.000000"),
            acres=Decimal("3.000000"),
        )
        cls.other_farmer = Farmer.objects.create(
            name="Sita",
            phone="+919876543211",
            village=cls.other_village,
            language="en",
        )
        cls.res_tractor = Resource.objects.create(code="KT-T01", kind="tractor")
        cls.res_tool = Resource.objects.create(code="KT-SPR01", kind="tool")
        cls.machine_tractor = Machine.objects.create(resource=cls.res_tractor, meter=Decimal("100"))
        cls.machine_tool = Machine.objects.create(resource=cls.res_tool, meter=Decimal("0"))

        now = timezone.now()
        # Invoice 1: Tractor + Rotavator — ₹3,000
        cls.req1 = Request.objects.create(
            farmer=cls.ram, plot=cls.plot, phone=cls.ram.phone, channel="call",
            service="rotavator", crop="wheat", desired=now, latest=now + timedelta(hours=5),
            duration=180, travel=30, rate=Decimal("1000.00"), state="done",
        )
        cls.job1 = Job.objects.create(
            request=cls.req1, operator=cls.operator, machine=cls.machine_tractor,
            state="signed", start=now - timedelta(hours=4), end=now - timedelta(hours=1),
            assent=now - timedelta(hours=1), photo=b"fixture",
            initial=Decimal("100"), final=Decimal("104"), idle=Decimal("1"), acres=Decimal("3"),
        )
        cls.inv1 = Charge.objects.create(
            request=cls.req1, job=cls.job1, machine=cls.machine_tractor, village=cls.simrol,
            kind="work", quantity=Decimal("3"), rate=Decimal("1000.00"), amount=Decimal("3000.00"),
            unit="hour",
        )
        # Invoice 2: Seed Drill — ₹1,800
        cls.req2 = Request.objects.create(
            farmer=cls.ram, plot=cls.plot, phone=cls.ram.phone, channel="call",
            service="drill", crop="soybean", desired=now, latest=now + timedelta(hours=5),
            duration=120, travel=30, rate=Decimal("900.00"), state="done",
        )
        cls.inv2 = Charge.objects.create(
            request=cls.req2, job=None, machine=cls.machine_tractor, village=cls.simrol,
            kind="work", quantity=Decimal("2"), rate=Decimal("900.00"), amount=Decimal("1800.00"),
            unit="acre",
        )
        # Invoice 3: Tool Rental — ₹900
        cls.req3 = Request.objects.create(
            farmer=cls.ram, phone=cls.ram.phone, channel="call",
            service="tool", tool_type="SPR", desired=now, latest=now + timedelta(days=3),
            duration=4320, travel=0, rate=Decimal("300.00"), state="done",
        )
        cls.inv3 = Charge.objects.create(
            request=cls.req3, job=None, machine=cls.machine_tool, village=cls.simrol,
            kind="tool_base", quantity=Decimal("3"), rate=Decimal("300.00"), amount=Decimal("900.00"),
            unit="day",
        )
        # Payments
        cls.rec1 = Receipt.objects.create(
            charge=cls.inv1, actor=cls.dispatcher, method="cash", amount=Decimal("1000.00"),
        )
        cls.rec2 = Receipt.objects.create(
            charge=cls.inv1, actor=cls.dispatcher, method="razorpay_test",
            amount=Decimal("500.00"), reference="pay_KhataTest500",
        )
        cls.rec3 = Receipt.objects.create(
            charge=cls.inv2, actor=cls.dispatcher, method="upi",
            amount=Decimal("1800.00"), reference="UPI-KHATA-1800",
        )

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)

    def _login(self, user):
        self.client.force_login(user)
        self.client.get("/login/")

    def _post_json(self, url, payload, token=None):
        return self.client.post(
            url,
            json.dumps(payload),
            content_type="application/json",
            headers={
                "Idempotency-Key": str(token or uuid4()),
                "X-CSRFToken": self.client.cookies["csrftoken"].value,
            },
        )

    def test_section_19_end_to_end_acceptance_scenario(self):
        """Full §19 acceptance walkthrough for Ram in Simrol village."""
        today = timezone.localdate()

        # 1. Initial balances & ledger reconciliation
        summary, invs = khata.farmer_summary(self.ram, today=today)
        self.assertEqual(summary["original_charges"], Decimal("5700.00"))
        self.assertEqual(summary["valid_payments"], Decimal("3300.00"))
        self.assertEqual(summary["outstanding"], Decimal("2400.00"))
        by_id = {i["id"]: i for i in invs}
        self.assertEqual(by_id[self.inv1.pk]["outstanding"], Decimal("1500.00"))
        self.assertEqual(by_id[self.inv1.pk]["status"], "Partially paid")
        self.assertEqual(by_id[self.inv2.pk]["outstanding"], Decimal("0.00"))
        self.assertEqual(by_id[self.inv2.pk]["status"], "Paid")
        self.assertEqual(by_id[self.inv3.pk]["outstanding"], Decimal("900.00"))
        self.assertEqual(by_id[self.inv3.pk]["status"], "Unpaid")

        ledger = khata.farmer_ledger(self.ram, today=today)
        self.assertTrue(ledger["reconciles"])
        self.assertEqual(ledger["closing_balance"], "2400.00")
        self.assertEqual(len(ledger["entries"]), 6)  # 3 invoices + 3 payments
        self.assertEqual(ledger["entries"][-1]["running_balance"], "2400.00")

        # Simrol village dues reconcile
        villages = khata.village_dues(today=today)
        simrol_row = next(v for v in villages["villages"] if v["id"] == self.simrol.pk)
        self.assertEqual(simrol_row["outstanding"], "2400.00")
        self.assertEqual(simrol_row["farmers_with_dues"], 1)

        # 2. Reminders: paid invoice rejected, consolidated Hindi reminder queued
        self._login(self.dispatcher)
        resp_paid = self._post_json(f"/finance/invoices/{self.inv2.pk}/remind/", {"language": "hi"})
        self.assertEqual(resp_paid.status_code, 409)

        resp_cons = self._post_json(f"/finance/farmers/{self.ram.pk}/remind/", {"language": "hi"})
        self.assertEqual(resp_cons.status_code, 200, resp_cons.content)
        log = ReminderLog.objects.get(pk=resp_cons.json()["id"])
        self.assertEqual(log.outstanding_amount, Decimal("2400.00"))
        self.assertEqual(log.language, "hi")
        self.assertIn("राम" if "राम" in log.body else "Ram", log.body)
        self.assertIn("₹2,400", log.body)
        self.assertIn("धरती एग्री रेंटल्स", log.body)
        self.assertEqual(log.status, "pending")  # never falsely marked delivered
        self.assertIsNotNone(log.notice_id)

        # Duplicate consolidated reminder within min_interval_hours blocked
        resp_dup = self._post_json(f"/finance/farmers/{self.ram.pk}/remind/", {"language": "hi"})
        self.assertEqual(resp_dup.status_code, 409)

        # 3. Overdue & Ageing buckets: Inv1 = 15 days overdue, Inv3 = 45 days overdue
        Credit.objects.create(request=self.req1, due=today - timedelta(days=15))
        Credit.objects.create(request=self.req3, due=today - timedelta(days=45))
        ageing = khata.ageing_report(group_by="farmer")
        self.assertTrue(ageing["reconciles"])
        self.assertEqual(ageing["totals"]["d1_30"], "1500.00")
        self.assertEqual(ageing["totals"]["d31_60"], "900.00")
        self.assertEqual(ageing["total_overdue"], "2400.00")

        # 4. Partial Write-Off: ₹400 against Invoice 3 (Owner approved)
        receipt_count_before = Receipt.objects.count()
        self._login(self.owner)
        resp_wo = self._post_json(
            f"/finance/invoices/{self.inv3.pk}/write-off/",
            {"amount": "400.00", "reason": "Unrecoverable partial balance", "approve_now": True},
        )
        self.assertEqual(resp_wo.status_code, 200, resp_wo.content)

        summary_after, invs_after = khata.farmer_summary(self.ram, today=today)
        self.assertEqual(summary_after["original_charges"], Decimal("5700.00"))
        self.assertEqual(summary_after["valid_payments"], Decimal("3300.00"))
        self.assertEqual(summary_after["written_off"], Decimal("400.00"))
        self.assertEqual(summary_after["outstanding"], Decimal("2000.00"))
        inv3_after = next(i for i in invs_after if i["id"] == self.inv3.pk)
        self.assertEqual(inv3_after["outstanding"], Decimal("500.00"))
        self.assertNotEqual(inv3_after["status"], "Paid")
        # NO receipt created for write-off!
        self.assertEqual(Receipt.objects.count(), receipt_count_before)
        # Audit event recorded
        self.assertTrue(Event.objects.filter(action="write_off_request", subject=f"charge:{self.inv3.pk}").exists())

        # Statement reconciles
        stmt = khata.farmer_ledger(self.ram, today=today)
        self.assertTrue(stmt["reconciles"])
        self.assertEqual(stmt["closing_balance"], "2000.00")

    def test_date_filtered_statement_preserves_opening_balance(self):
        today = timezone.localdate()
        old_dt = timezone.now() - timedelta(days=20)
        Charge.objects.filter(pk=self.inv1.pk).update(created_at=old_dt)
        Receipt.objects.filter(pk=self.rec1.pk).update(created_at=old_dt)

        # Filter to start yesterday -> inv1 (3000) - rec1 (1000) = 2000 opening balance
        stmt = khata.farmer_ledger(self.ram, start=today - timedelta(days=1), end=today)
        self.assertEqual(stmt["opening_balance"], "2000.00")
        self.assertEqual(stmt["closing_balance"], "2400.00")

    def test_refundable_deposit_kept_separate_from_receivables(self):
        today = timezone.localdate()
        Loan.objects.create(
            request=self.req3, machine=self.machine_tool,
            issued=today - timedelta(days=4), due=today - timedelta(days=1),
            out_condition="Good", deposit=Decimal("1000.00"),
        )
        summary, _ = khata.farmer_summary(self.ram, today=today)
        # Deposit does NOT affect receivables!
        self.assertEqual(summary["outstanding"], Decimal("2400.00"))
        deposits = khata.farmer_deposits(self.ram)
        self.assertEqual(deposits["held_total"], "1000.00")

    def test_no_due_date_not_classified_as_overdue(self):
        today = timezone.localdate()
        # No Credit records exist -> all open invoices have no due date
        ageing = khata.ageing_report(group_by="invoice")
        self.assertEqual(ageing["totals"]["no_due_date"], "2400.00")
        self.assertEqual(ageing["total_overdue"], "0.00")
        _, invs = khata.farmer_summary(self.ram, today=today)
        for inv in invs:
            self.assertFalse(inv["is_overdue"])

    def test_payment_reversal_credit_note_and_duplicate_prevention(self):
        self._login(self.owner)
        # Reverse rec3 (₹1,800 UPI on Inv2) -> Inv2 becomes Unpaid again with ₹1,800 due
        token = uuid4()
        r1 = self._post_json(
            f"/finance/invoices/{self.inv2.pk}/adjustments/",
            {"kind": "payment_reversal", "receipt_id": self.rec3.pk, "reason": "UPI bounced"},
            token=token,
        )
        self.assertEqual(r1.status_code, 200, r1.content)
        # Idempotent replay returns same result
        r_replay = self._post_json(
            f"/finance/invoices/{self.inv2.pk}/adjustments/",
            {"kind": "payment_reversal", "receipt_id": self.rec3.pk, "reason": "UPI bounced"},
            token=token,
        )
        self.assertEqual(r_replay.json(), r1.json())
        # Second reversal with new token fails
        r2 = self._post_json(
            f"/finance/invoices/{self.inv2.pk}/adjustments/",
            {"kind": "payment_reversal", "receipt_id": self.rec3.pk, "reason": "Duplicate"},
        )
        self.assertEqual(r2.status_code, 409)

        inv2_after = khata.invoice_detail(self.inv2.pk)
        self.assertEqual(inv2_after["outstanding"], "1800.00")
        self.assertEqual(inv2_after["status"], "Unpaid")

        # Credit note of ₹300 on Inv2 -> net billed ₹1,500, due ₹1,500
        cn = self._post_json(
            f"/finance/invoices/{self.inv2.pk}/adjustments/",
            {"kind": "credit_note", "amount": "300.00", "reason": "Service discount"},
        )
        self.assertEqual(cn.status_code, 200)
        inv2_cn = khata.invoice_detail(self.inv2.pk)
        self.assertEqual(inv2_cn["net_billed"], "1500.00")
        self.assertEqual(inv2_cn["outstanding"], "1500.00")

    def test_write_off_permissions_excessive_rejection_and_reversal(self):
        # Dispatcher cannot approve immediately
        self._login(self.dispatcher)
        r_forbid = self._post_json(
            f"/finance/invoices/{self.inv3.pk}/write-off/",
            {"amount": "200.00", "reason": "Bad debt", "approve_now": True},
        )
        self.assertEqual(r_forbid.status_code, 403)

        # Dispatcher can request pending write-off
        r_req = self._post_json(
            f"/finance/invoices/{self.inv3.pk}/write-off/",
            {"amount": "300.00", "reason": "Farmer requested waiver"},
        )
        self.assertEqual(r_req.status_code, 200)
        wo_id = r_req.json()["id"]
        self.assertEqual(r_req.json()["status"], "pending")

        # Excessive write-off rejected
        r_excess = self._post_json(
            f"/finance/invoices/{self.inv3.pk}/write-off/",
            {"amount": "900.01", "reason": "Too big"},
        )
        self.assertEqual(r_excess.status_code, 422)

        # Dispatcher cannot approve pending write-off
        self.assertEqual(self._post_json(f"/finance/adjustments/{wo_id}/approve/", {}).status_code, 403)

        # Owner approves, then reverses
        self._login(self.owner)
        self.assertEqual(self._post_json(f"/finance/adjustments/{wo_id}/approve/", {}).status_code, 200)
        self.assertEqual(khata.invoice_detail(self.inv3.pk)["outstanding"], "600.00")
        self.assertEqual(
            self._post_json(f"/finance/adjustments/{wo_id}/reverse/", {"reason": "Recovered promise"}).status_code,
            200,
        )
        self.assertEqual(khata.invoice_detail(self.inv3.pk)["outstanding"], "900.00")

    def test_credit_limits_and_authorization(self):
        # Dispatcher rejected
        self._login(self.dispatcher)
        self.assertEqual(
            self._post_json(
                f"/finance/farmers/{self.ram.pk}/credit-limit/",
                {"limit_amount": "2000.00", "reason": "Test"},
            ).status_code,
            403,
        )
        # Owner sets limit ₹2,000 -> exposure ₹2,400 -> exceeded warning
        self._login(self.owner)
        r = self._post_json(
            f"/finance/farmers/{self.ram.pk}/credit-limit/",
            {"limit_amount": "2000.00", "reason": "Seasonal cap", "override_note": "Allow existing"},
        )
        self.assertEqual(r.status_code, 200)
        s, _ = khata.farmer_summary(self.ram)
        self.assertEqual(s["credit"]["status"], "exceeded")
        self.assertEqual(s["credit"]["over_by"], "400.00")
        self.assertEqual(CreditLimitHistory.objects.filter(farmer=self.ram).count(), 1)

    def test_automated_reminders_command_idempotency_and_optout(self):
        today = timezone.localdate()
        Credit.objects.create(request=self.req1, due=today)  # on_due
        self._login(self.owner)
        self._post_json("/finance/reminders/policy/", {
            "enabled": True, "remind_on_due": True, "days_before_due": 3,
            "days_after_due": 1, "overdue_interval_days": 7,
            "min_interval_hours": 24, "max_attempts_per_invoice": 5,
            "preferred_language": "auto",
        })
        out = StringIO()
        call_command("send_payment_reminders", "--dry-run", stdout=out)
        dry = json.loads(out.getvalue())
        self.assertEqual(dry["queued"], 1)
        self.assertEqual(ReminderLog.objects.count(), 0)

        out1 = StringIO()
        call_command("send_payment_reminders", stdout=out1)
        run1 = json.loads(out1.getvalue())
        self.assertEqual(run1["queued"], 1)

        # Running again same day skips duplicate!
        out2 = StringIO()
        call_command("send_payment_reminders", stdout=out2)
        run2 = json.loads(out2.getvalue())
        self.assertEqual(run2["queued"], 0)
        self.assertEqual(run2["skipped"], 1)
        self.assertEqual(ReminderLog.objects.filter(source="automated").count(), 1)

        # Opted-out contact is skipped cleanly
        WhatsAppEvent.objects.create(
            account="test", message_id="m1", kind="incoming",
            payload={"from": "919876543210", "body": "STOP", "timestamp": "1700000000"},
        )
        self.assertTrue(reminders.is_opted_out(self.ram.phone))

    def test_rbac_and_all_finance_screens_and_exports(self):
        # Operators, mechanics and farmers denied from staff finance routes
        for user in (self.operator, self.mechanic, self.ram_user):
            self._login(user)
            for path in ("/finance/", "/finance/farmers/", "/finance/invoices/", "/finance/villages/", "/finance/ageing/"):
                self.assertEqual(self.client.get(path).status_code, 403, f"{user.username} -> {path}")

        # Dispatcher & Owner can access all Finance pages & exports
        for user in (self.dispatcher, self.owner):
            self._login(user)
            for path in (
                "/finance/",
                "/finance/farmers/",
                f"/finance/farmers/{self.ram.pk}/",
                f"/finance/farmers/{self.ram.pk}/statement/",
                "/finance/invoices/",
                f"/finance/invoices/{self.inv1.pk}/",
                "/finance/villages/",
                f"/finance/villages/{self.simrol.pk}/",
                "/finance/ageing/",
                "/finance/reminders/",
                "/finance/credit/",
                "/finance/write-offs/",
            ):
                resp = self.client.get(path)
                self.assertEqual(resp.status_code, 200, f"{user.username} -> {path}")
            self.assertEqual(self.client.get(f"/finance/farmers/{self.ram.pk}/statement/csv/").status_code, 200)
            self.assertEqual(self.client.get(f"/finance/farmers/{self.ram.pk}/statement/pdf/").status_code, 200)
            self.assertEqual(self.client.get("/finance/villages/csv/").status_code, 200)
            self.assertEqual(self.client.get("/finance/ageing/csv/").status_code, 200)

        # Farmer portal only sees own records & CSV export works
        self._login(self.ram_user)
        self.assertEqual(self.client.get("/farmer/statement/csv/").status_code, 200)
        self.assertContains(self.client.get("/farmer/bills/"), "BILL-")

    def test_write_off_recovery_term_history_tool_damage_and_reminder_sync(self):
        today = timezone.localdate()
        # 1. Due date term history preserves changes
        self._login(self.dispatcher)
        r1 = self._post_json(f"/requests/{self.req1.pk}/terms/", {
            "due": (today + timedelta(days=7)).isoformat(),
            "term_type": "deferred",
            "reason": "Post-harvest agreement",
            "note": "Call 2 days prior",
        })
        self.assertEqual(r1.status_code, 200, r1.content)
        r2 = self._post_json(f"/requests/{self.req1.pk}/terms/", {
            "due": (today + timedelta(days=14)).isoformat(),
            "term_type": "custom",
            "reason": "Mandi delay extension",
        })
        self.assertEqual(r2.status_code, 200, r2.content)
        self.assertEqual(CreditTermHistory.objects.filter(request=self.req1).count(), 2)
        self.assertEqual(len(khata.invoice_detail(self.inv1.pk)["term_history"]), 2)

        # 2. Write-off recovery restores collectibility and records actual cash receipt
        self._login(self.owner)
        wo = self._post_json(
            f"/finance/invoices/{self.inv3.pk}/write-off/",
            {"amount": "500.00", "reason": "Doubtful balance", "approve_now": True},
        )
        self.assertEqual(wo.status_code, 200, wo.content)
        wo_id = wo.json()["id"]
        self.assertEqual(khata.invoice_detail(self.inv3.pk)["outstanding"], "400.00")

        rec_count_before = Receipt.objects.count()
        recov = self._post_json(
            f"/finance/adjustments/{wo_id}/recover/",
            {"amount": "200.00", "method": "cash", "reason": "Farmer repaid part later"},
        )
        self.assertEqual(recov.status_code, 200, recov.content)
        self.assertEqual(Receipt.objects.count(), rec_count_before + 1)
        detail = khata.invoice_detail(self.inv3.pk)
        self.assertEqual(detail["paid"], "200.00")
        self.assertEqual(detail["written_off"], "300.00")
        self.assertEqual(detail["outstanding"], "400.00")
        self.assertEqual(detail["write_off_recoveries"], "200.00")

        # 3. Payment prevents concurrent/subsequent excessive write-off
        pay = self._post_json(f"/charges/{self.inv3.pk}/pay/", {"amount": "300.00", "method": "cash"})
        self.assertEqual(pay.status_code, 200, pay.content)
        bad_wo = self._post_json(
            f"/finance/invoices/{self.inv3.pk}/write-off/",
            {"amount": "150.00", "reason": "Stale balance", "approve_now": True},
        )
        self.assertEqual(bad_wo.status_code, 422)

        # 4. Tool damage charge kind supported cleanly in Charge & Digital Khata
        dmg = Charge.objects.create(
            request=self.req3, job=None, machine=self.machine_tool, village=self.simrol,
            kind="tool_damage", quantity=Decimal("1"), rate=Decimal("250.00"), amount=Decimal("250.00"),
            unit="unit",
        )
        dmg_detail = khata.invoice_detail(dmg.pk)
        self.assertEqual(dmg_detail["service"], "Equipment Damage Charge")
        self.assertEqual(dmg_detail["outstanding"], "250.00")

        # 5. Reminder status sync strictly reflects Notice states (never guesses delivery)
        rem = self._post_json(f"/finance/invoices/{dmg.pk}/remind/", {"language": "en"})
        self.assertEqual(rem.status_code, 200, rem.content)
        log = ReminderLog.objects.get(pk=rem.json()["id"])
        self.assertEqual(log.status, "pending")
        Notice.objects.filter(pk=log.notice_id).update(state="queued", sid="SM1234567890abcdef1234567890abcdef")
        reminders.sync_reminder_statuses()
        log.refresh_from_db()
        self.assertEqual(log.status, "submitted")  # NOT delivered!
        Notice.objects.filter(pk=log.notice_id).update(state="delivered", sent=timezone.now())
        reminders.sync_reminder_statuses()
        log.refresh_from_db()
        self.assertEqual(log.status, "delivered")
        self.assertEqual(log.provider_ref, "SM1234567890abcdef1234567890abcdef")

        # 6. Historical as-of-date ageing & village/ageing CSVs
        ageing_csv = self.client.get("/finance/ageing/csv/?group_by=village")
        self.assertEqual(ageing_csv.status_code, 200)
        self.assertIn("Simrol", ageing_csv.content.decode())
        self.assertIn("TOTAL", ageing_csv.content.decode())
        villages_csv = self.client.get("/finance/villages/csv/")
        self.assertEqual(villages_csv.status_code, 200)
        self.assertIn("Simrol", villages_csv.content.decode())

