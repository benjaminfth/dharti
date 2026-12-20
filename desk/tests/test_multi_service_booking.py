"""Automated tests for the Multi-Service Equipment Booking System Redesign (§25 & §26)."""
import json
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from PIL import Image

from desk import booking_orders
from desk.models import (
    BookingOrder,
    Business,
    Deal,
    EquipmentType,
    Event,
    Farmer,
    Gate,
    Notice,
    Plot,
    Request,
    Resource,
    Slot,
    Village,
)
from desk.queries import dashboard_context
from field.models import Job, Loan, Machine
from ledger.models import Charge


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class MultiServiceBookingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Gate.objects.get_or_create(pk=1, defaults={"label": "main"})
        Business.objects.get_or_create(
            pk=1,
            defaults={
                "name": "Dharti Agri Rentals",
                "rotavator": Decimal("1000.00"),
                "drill": Decimal("900.00"),
                "combine": Decimal("2000.00"),
                "tool": Decimal("300.00"),
            },
        )
        cls.g_owner, _ = Group.objects.get_or_create(name="O")
        cls.g_disp, _ = Group.objects.get_or_create(name="D")
        cls.g_op, _ = Group.objects.get_or_create(name="F")
        cls.g_farmer, _ = Group.objects.get_or_create(name="Farmer")

        cls.owner = User.objects.create_user("msb_owner", password="synthetic-password-1")
        cls.owner.groups.add(cls.g_owner)
        cls.dispatcher = User.objects.create_user("msb_disp", password="synthetic-password-1")
        cls.dispatcher.groups.add(cls.g_disp)
        cls.operator = User.objects.create_user("msb_op", password="synthetic-password-1")
        cls.operator.groups.add(cls.g_op)

        cls.village = Village.objects.create(district="Indore", name="Simrol", factor=Decimal("1.000000"))

        cls.farmer_user = User.objects.create_user("msb_farmer", password="synthetic-password-1")
        cls.farmer_user.groups.add(cls.g_farmer)
        cls.farmer = Farmer.objects.create(
            user=cls.farmer_user, name="Ramesh", phone="+919876501234",
            village=cls.village, language="en",
        )
        cls.north = Plot.objects.create(
            farmer=cls.farmer, village=cls.village, label="North Field",
            original=Decimal("3.000000"), unit="acre", factor=Decimal("1.000000"), acres=Decimal("3.000000"),
        )
        cls.south = Plot.objects.create(
            farmer=cls.farmer, village=cls.village, label="South Field",
            original=Decimal("4.000000"), unit="acre", factor=Decimal("1.000000"), acres=Decimal("4.000000"),
        )

        cls.other_user = User.objects.create_user("msb_other", password="synthetic-password-1")
        cls.other_user.groups.add(cls.g_farmer)
        cls.other_farmer = Farmer.objects.create(
            user=cls.other_user, name="Suresh", phone="+919876509999",
            village=cls.village, language="hi",
        )
        cls.other_plot = Plot.objects.create(
            farmer=cls.other_farmer, village=cls.village, label="Other Plot",
            original=Decimal("5.000000"), unit="acre", factor=Decimal("1.000000"), acres=Decimal("5.000000"),
        )

        for idx, (code, name, behavior) in enumerate((
            ("tractor", "Tractor", "tractor"),
            ("rotavator", "Rotavator", "rotavator"),
            ("drill", "Seed Drill", "drill"),
            ("combine", "Combine Harvester", "combine"),
            ("reaper", "Straw Reaper", "reaper"),
            ("tool", "Small Tools", "tool"),
        ), start=1):
            EquipmentType.objects.get_or_create(
                code=code, defaults={"name": name, "behavior": behavior, "position": idx, "active": True}
            )

        cls.res_op = Resource.objects.create(code="OP-MSB", kind="operator", operator=cls.operator)
        cls.res_tractor1 = Resource.objects.create(code="T-MSB1", kind="tractor", equipment_type_id="tractor")
        cls.res_tractor2 = Resource.objects.create(code="T-MSB2", kind="tractor", equipment_type_id="tractor")
        cls.res_rota = Resource.objects.create(code="R-MSB1", kind="rotavator", equipment_type_id="rotavator")
        cls.res_drill = Resource.objects.create(code="D-MSB1", kind="drill", equipment_type_id="drill")
        cls.res_combine = Resource.objects.create(code="C-MSB1", kind="combine", equipment_type_id="combine")
        cls.res_reaper = Resource.objects.create(code="SR-MSB1", kind="reaper", equipment_type_id="reaper")
        cls.res_spr1 = Resource.objects.create(code="SPR01", kind="tool", equipment_type_id="tool")
        cls.res_spr2 = Resource.objects.create(code="SPR02", kind="tool", equipment_type_id="tool")

        cls.machine_tractor1 = Machine.objects.create(resource=cls.res_tractor1, meter=Decimal("100"))
        cls.machine_combine = Machine.objects.create(resource=cls.res_combine, meter=Decimal("50"))

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)

    def _login(self, user):
        self.client.force_login(user)
        self.client.get("/login/")

    def _submit_order(self, lines, note="", token=None):
        return self.client.post(
            "/farmer/equipment/",
            json.dumps({"lines": lines, "note": note}),
            content_type="application/json",
            headers={
                "Idempotency-Key": str(token or uuid4()),
                "X-CSRFToken": self.client.cookies["csrftoken"].value,
                "Accept": "application/json",
            },
        )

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

    def test_section_26_end_to_end_acceptance_scenario(self):
        """Full §26 acceptance scenario: 4-line ₹14,600 order -> dispatch -> cancel -> work -> bill."""
        self._login(self.farmer_user)
        d1 = (timezone.localdate() + timedelta(days=2)).isoformat()
        d2 = (timezone.localdate() + timedelta(days=3)).isoformat()
        d3 = (timezone.localdate() + timedelta(days=30)).isoformat()
        d4 = (timezone.localdate() + timedelta(days=5)).isoformat()

        lines = [
            {"service": "rotavator", "plot": self.north.pk, "crop": "Wheat", "quantity": "3",
             "service_date": d1, "preferred_time": "08:00"},
            {"service": "drill", "plot": self.north.pk, "crop": "Wheat", "quantity": "2",
             "service_date": d2, "preferred_time": "09:00", "prerequisite_index": 0},
            {"service": "combine", "plot": self.south.pk, "crop": "Soybean", "quantity": "4",
             "service_date": d3, "preferred_time": "07:00"},
            {"service": "tool", "tool_type": "SPR", "quantity": "2", "days": 3,
             "service_date": d4, "preferred_time": "10:00"},
        ]

        # Idempotent replay check
        token = uuid4()
        r1 = self._submit_order(lines, note="Call before arrival", token=token)
        self.assertEqual(r1.status_code, 200, r1.content)
        r_dup = self._submit_order(lines, note="Call before arrival", token=token)
        self.assertEqual(r_dup.json(), r1.json())
        self.assertEqual(BookingOrder.objects.count(), 1)
        self.assertEqual(Request.objects.count(), 4)
        self.assertEqual(Notice.objects.filter(kind="order_ack").count(), 1)

        order = BookingOrder.objects.get()
        req1, req2, req3, req4 = list(Request.objects.filter(order=order).order_by("pk"))
        self.assertEqual(req1.estimated_amount, Decimal("3000.00"))
        self.assertEqual(req2.estimated_amount, Decimal("1800.00"))
        self.assertEqual(req3.estimated_amount, Decimal("8000.00"))
        self.assertEqual(req4.estimated_amount, Decimal("1800.00"))
        self.assertEqual(req2.prerequisite_id, req1.pk)

        summary = booking_orders.summarize_order(order, [req1, req2, req3, req4])
        self.assertEqual(summary["known_subtotal"], Decimal("14600.00"))
        self.assertEqual(summary["deposit_estimate"], Decimal("2000.00"))
        self.assertFalse(summary["has_unknown"])
        self.assertEqual(summary["status"], "Submitted")

        # Confirmation & order detail pages render without Charge creation
        self.assertFalse(Charge.objects.exists())
        detail_page = self.client.get(f"/farmer/orders/{order.pk}/?submitted=1")
        self.assertContains(detail_page, "14,600.00")
        self.assertContains(detail_page, f"ORD-{order.pk:06d}")
        self.assertNotContains(detail_page, "Cancel entire order")

        # My Bookings listing shows order row and has NO cancel buttons
        bookings_page = self.client.get("/farmer/bookings/")
        self.assertContains(bookings_page, f"ORD-{order.pk:06d}")
        self.assertNotContains(bookings_page, "/cancel/")

        # Dispatcher independently queues and reserves Line 1 (Rotavator) & Line 4 (2 Sprayers)
        self._login(self.dispatcher)
        self.assertEqual(self.client.get(f"/board/orders/{order.pk}/").status_code, 200)
        q1 = self._post_json(f"/requests/{req1.pk}/queue/", {
            "version": req1.version, "farmer": self.farmer.pk, "service": "rotavator",
            "plot": self.north.pk, "crop": "Wheat",
            "desired": req1.desired.isoformat(), "latest": req1.latest.isoformat(),
            "duration": 180, "travel": 30,
        })
        self.assertEqual(q1.status_code, 200, q1.content)
        req1.refresh_from_db()
        res1 = self._post_json(f"/requests/{req1.pk}/reserve/", {
            "version": req1.version,
            "start": req1.desired.isoformat(),
            "resources": [self.res_tractor1.pk, self.res_rota.pk, self.res_op.pk],
        })
        self.assertEqual(res1.status_code, 200, res1.content)

        # Mixed order status becomes "Partially scheduled"
        order_lines = list(Request.objects.filter(order=order).order_by("pk"))
        self.assertEqual(booking_orders.derive_order_status(order_lines), "Partially scheduled")

        # Farmer cancels eligible unassigned Line 3 (Combine) without affecting Line 1, 2 or 4
        self._login(self.farmer_user)
        c3 = self.client.post(f"/farmer/bookings/{req3.pk}/cancel/", {
            "version": req3.version, "reason": "Harvest postponed", "token": uuid4(),
            "csrfmiddlewaretoken": self.client.cookies["csrftoken"].value,
        })
        self.assertRedirects(c3, f"/farmer/bookings/{req3.pk}/")
        req1.refresh_from_db(); req2.refresh_from_db(); req3.refresh_from_db(); req4.refresh_from_db()
        self.assertEqual(req3.state, "cancelled")
        self.assertEqual(req1.state, "reserved")
        self.assertEqual(req2.state, "lead")
        self.assertEqual(req4.state, "lead")
        self.assertEqual(booking_orders.derive_order_status([req1, req2, req3, req4]), "Partially scheduled")

        # Operator executes Line 1 -> Job -> Charge created ONLY for completed work (₹3,000)
        self._login(self.operator)
        with patch("field.services.now", return_value=req1.desired):
            start_res = self._post_json(f"/requests/{req1.pk}/start/", {"version": req1.version, "initial": "100"})
            self.assertEqual(start_res.status_code, 200, start_res.content)
            job_id = start_res.json()["id"]
        photo = BytesIO()
        Image.new("RGB", (8, 8)).save(photo, format="PNG")
        with patch("field.services.now", return_value=req1.desired + timedelta(hours=3)):
            with override_settings(WAGE_RATE="150.00"):
                fin = self.client.post(
                    f"/jobs/{job_id}/finish/",
                    {"final": "103", "idle": "0", "acres": "3", "assent": "true",
                     "photo": SimpleUploadedFile("proof.png", photo.getvalue(), "image/png")},
                    headers={
                        "Idempotency-Key": str(uuid4()),
                        "X-CSRFToken": self.client.cookies["csrftoken"].value,
                    },
                )
        self.assertEqual(fin.status_code, 200, fin.content)
        self.assertEqual(Charge.objects.count(), 1)
        self.assertEqual(Charge.objects.get().amount, Decimal("3000.00"))
        req1.refresh_from_db()
        self.assertEqual(req1.state, "done")
        self.assertEqual(booking_orders.derive_order_status([req1, req2, req3, req4]), "Partially completed")

    def test_multi_tool_checkout_return_and_billing(self):
        """Multi-unit tool rental reserves 2 tools, issues 2 Loans, and bills 2 * 3 days * ₹300 = ₹1,800."""
        self._login(self.farmer_user)
        d = (timezone.localdate() + timedelta(days=1)).isoformat()
        res = self._submit_order([
            {"service": "tool", "tool_type": "SPR", "quantity": "2", "days": 3,
             "service_date": d, "preferred_time": "08:00"},
        ])
        self.assertEqual(res.status_code, 200, res.content)
        req = Request.objects.get(order_id=res.json()["id"])

        self._login(self.dispatcher)
        self._post_json(f"/requests/{req.pk}/queue/", {
            "version": req.version, "farmer": self.farmer.pk, "service": "tool", "tool_type": "SPR",
            "desired": req.desired.isoformat(), "latest": req.latest.isoformat(),
            "duration": 4320, "travel": 0,
        })
        req.refresh_from_db()
        resv = self._post_json(f"/requests/{req.pk}/reserve/", {
            "version": req.version, "start": req.desired.isoformat(),
            "resources": [self.res_spr1.pk, self.res_spr2.pk],
        })
        self.assertEqual(resv.status_code, 200, resv.content)

        issue_dt = req.desired
        due_day = (timezone.localdate(issue_dt) + timedelta(days=3)).isoformat()
        with patch("field.custody.counter_time", return_value=issue_dt):
            l1 = self._post_json(f"/requests/{req.pk}/checkout/", {"condition": "Good", "due": due_day, "deposit": "1000.00"})
            l2 = self._post_json(f"/requests/{req.pk}/checkout/", {"condition": "Good", "due": due_day, "deposit": "1000.00"})
            self.assertEqual(l1.status_code, 200, l1.content)
            self.assertEqual(l2.status_code, 200, l2.content)
            self.assertEqual(Loan.objects.filter(request=req).count(), 2)
        with patch("field.custody.counter_time", return_value=issue_dt + timedelta(days=3)):
            r1 = self._post_json(f"/loans/{l1.json()['id']}/return/", {"condition": "Good", "damage": "0.00"})
            self.assertEqual(r1.status_code, 200, r1.content)
            self.assertFalse(Charge.objects.filter(request=req).exists())  # Wait until both returned!
            r2 = self._post_json(f"/loans/{l2.json()['id']}/return/", {"condition": "Good", "damage": "0.00"})
            self.assertEqual(r2.status_code, 200, r2.content)
        charge = Charge.objects.get(request=req, kind="tool_base")
        self.assertEqual(charge.quantity, Decimal("6"))  # 2 tools * 3 days
        self.assertEqual(charge.amount, Decimal("1800.00"))

    def test_straw_reaper_unconfirmed_rate_and_incomplete_subtotal(self):
        self._login(self.farmer_user)
        d = (timezone.localdate() + timedelta(days=2)).isoformat()
        res = self._submit_order([
            {"service": "combine", "plot": self.south.pk, "crop": "Wheat", "quantity": "4", "service_date": d, "preferred_time": "08:00"},
            {"service": "reaper", "plot": self.south.pk, "crop": "Wheat", "quantity": "4", "service_date": d, "preferred_time": "12:00", "prerequisite_index": 0},
        ])
        self.assertEqual(res.status_code, 200, res.content)
        order = BookingOrder.objects.get(pk=res.json()["id"])
        page = self.client.get(f"/farmer/orders/{order.pk}/")
        self.assertContains(page, "8,000.00")
        self.assertContains(page, "Rate to be confirmed")
        self.assertContains(page, "Incomplete")

    def test_atomic_rollback_and_validation_security(self):
        self._login(self.farmer_user)
        d = (timezone.localdate() + timedelta(days=2)).isoformat()

        # 1. Second line invalid (exceeds North Field 3 acres) -> ENTIRE order rolls back!
        bad = self._submit_order([
            {"service": "rotavator", "plot": self.north.pk, "crop": "Wheat", "quantity": "2", "service_date": d, "preferred_time": "08:00"},
            {"service": "drill", "plot": self.north.pk, "crop": "Wheat", "quantity": "5", "service_date": d, "preferred_time": "11:00"},
        ])
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(BookingOrder.objects.count(), 0)
        self.assertEqual(Request.objects.count(), 0)

        # 2. Other farmer's field rejected (404)
        idor_plot = self._submit_order([
            {"service": "rotavator", "plot": self.other_plot.pk, "crop": "Wheat", "quantity": "2", "service_date": d, "preferred_time": "08:00"},
        ])
        self.assertEqual(idor_plot.status_code, 404)

        # 3. Manipulated client rate/estimate ignored (server computes ₹2,000)
        tamper = self._submit_order([
            {"service": "rotavator", "plot": self.north.pk, "crop": "Wheat", "quantity": "2",
             "rate": "1.00", "estimate": "2.00", "service_date": d, "preferred_time": "08:00"},
        ])
        self.assertEqual(tamper.status_code, 200)
        req = Request.objects.get()
        self.assertEqual(req.estimated_amount, Decimal("2000.00"))

        # 4. Other farmer cannot view order (404), and cannot access staff order endpoint (403)
        order_id = tamper.json()["id"]
        self._login(self.other_user)
        self.assertEqual(self.client.get(f"/farmer/orders/{order_id}/").status_code, 404)
        self.assertEqual(self.client.get(f"/board/orders/{order_id}/").status_code, 403)

    def test_availability_bottleneck_and_no_duplicate_auto_reaper(self):
        # Bottleneck check: 2 tractors exist, only 1 seed drill -> if 1 drill slot exists, drill is unavailable!
        d = timezone.localdate() + timedelta(days=4)
        start = timezone.make_aware(timezone.datetime.combine(d, timezone.datetime.min.time().replace(hour=8)))
        end = start + timedelta(hours=3)
        dummy = Request.objects.create(farmer=self.farmer, phone=self.farmer.phone, channel="call")
        Slot.objects.create(resource=self.res_drill, request=dummy, start=start, end=end, reason="booking")
        avail = booking_orders.availability_guidance("drill", desired=start, latest=end)
        self.assertEqual(avail["code"], "unavailable")

        # Prevent duplicate auto-reaper when farmer already requested reaper linked to combine
        self._login(self.farmer_user)
        res = self._submit_order([
            {"service": "combine", "plot": self.south.pk, "crop": "Wheat", "quantity": "4",
             "service_date": d.isoformat(), "preferred_time": "08:00"},
            {"service": "reaper", "plot": self.south.pk, "crop": "Wheat", "quantity": "4",
             "service_date": (d + timedelta(days=1)).isoformat(), "preferred_time": "08:00", "prerequisite_index": 0},
        ])
        self.assertEqual(res.status_code, 200)
        order = BookingOrder.objects.get(pk=res.json()["id"])
        combine_req, reaper_req = list(Request.objects.filter(order=order).order_by("pk"))

        self._login(self.dispatcher)
        self._post_json(f"/requests/{combine_req.pk}/queue/", {
            "version": combine_req.version, "farmer": self.farmer.pk, "service": "combine",
            "plot": self.south.pk, "crop": "Wheat",
            "desired": combine_req.desired.isoformat(), "latest": combine_req.latest.isoformat(),
            "duration": 120, "travel": 30,
        })
        combine_req.refresh_from_db()
        self._post_json(f"/requests/{combine_req.pk}/reserve/", {
            "version": combine_req.version, "start": combine_req.desired.isoformat(),
            "resources": [self.res_combine.pk, self.res_op.pk],
        })
        self._login(self.operator)
        with patch("field.services.now", return_value=combine_req.desired):
            job_id = self._post_json(f"/requests/{combine_req.pk}/start/", {"version": combine_req.version + 1, "initial": "50"}).json()["id"]
        photo = BytesIO()
        Image.new("RGB", (8, 8)).save(photo, format="PNG")
        with patch("field.services.now", return_value=combine_req.desired + timedelta(hours=2)):
            with override_settings(WAGE_RATE="150.00"):
                self.client.post(
                    f"/jobs/{job_id}/finish/",
                    {"final": "52", "idle": "0", "acres": "4", "assent": "true",
                     "photo": SimpleUploadedFile("p.png", photo.getvalue(), "image/png")},
                    headers={
                        "Idempotency-Key": str(uuid4()),
                        "X-CSRFToken": self.client.cookies["csrftoken"].value,
                    },
                )
        # Still ONLY the farmer's requested reaper line exists — no duplicate auto-reaper!
        self.assertEqual(Request.objects.filter(service="reaper").count(), 1)
        self.assertEqual(Request.objects.get(service="reaper").pk, reaper_req.pk)

    def test_hindi_localization_and_owner_pipeline_separation(self):
        self.farmer.language = "hi"
        self.farmer.save(update_fields=["language"])
        self._login(self.farmer_user)
        page = self.client.get("/farmer/equipment/")
        self.assertContains(page, "नई बुकिंग")
        self.assertContains(page, "एक और सेवा जोड़ें")

        d = (timezone.localdate() + timedelta(days=2)).isoformat()
        res = self._submit_order([
            {"service": "rotavator", "plot": self.north.pk, "crop": "Wheat", "quantity": "2",
             "service_date": d, "preferred_time": "08:00"},
            {"service": "drill", "plot": self.south.pk, "crop": "Soybean", "quantity": "3",
             "service_date": (timezone.localdate() + timedelta(days=3)).isoformat(), "preferred_time": "09:00"},
        ])
        self.assertEqual(res.status_code, 200)
        # Hindi order acknowledgement notice created
        ack_notice = Notice.objects.get(kind="order_ack")
        self.assertIn("बुकिंग ऑर्डर", ack_notice.body)

        # Owner dashboard distinguishes order count (1) from request count (2) and pipeline from revenue
        ctx = dashboard_context(timezone.localdate() + timedelta(days=2))
        oo = ctx["owner_orders"]
        self.assertEqual(oo["total_orders"], 1)
        self.assertEqual(oo["total_requests"], 2)
        self.assertEqual(oo["estimated_pipeline"], "4700.00")
        self.assertFalse(Charge.objects.exists())
