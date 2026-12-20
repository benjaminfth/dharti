import json
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings
from django.utils import timezone

from desk.bundles import unavailable
from desk.models import (
    EquipmentCustody,
    EquipmentType,
    Farmer,
    FarmerRegistration,
    Plot,
    Request,
    Resource,
    Slot,
    Village,
)
from field.custody import checkout, return_tool
from field.models import Machine


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class FarmerUiAndEquipmentTrackingTests(TestCase):
    def setUp(self):
        self.village = Village.objects.create(name="Village 14", district="Indore", factor=1)
        self.d_group = Group.objects.get_or_create(name="D")[0]
        self.f_group = Group.objects.get_or_create(name="F")[0]
        self.dispatcher = User.objects.create_user("disp", password="pw")
        self.dispatcher.groups.add(self.d_group)
        self.operator_user = User.objects.create_user("op1", password="pw", first_name="Ramesh")
        self.operator_user.groups.add(self.f_group)
        self.farmer = Farmer.objects.create(
            name="Anita Choudhary", phone="+919826011005", village=self.village
        )
        self.plot = Plot.objects.create(
            farmer=self.farmer, village=self.village, label="Canal Side Field",
            original=Decimal("5"), unit="acre", factor=Decimal("1"), acres=Decimal("5"),
        )
        EquipmentType.objects.get_or_create(
            code="tractor", defaults={"name": "Tractor", "behavior": "tractor", "position": 1, "requires_tractor": False, "requires_operator": False, "bookable": True, "rate": Decimal("800.00")}
        )
        EquipmentType.objects.get_or_create(
            code="rotavator", defaults={"name": "Rotavator", "behavior": "rotavator", "position": 2, "requires_tractor": True, "requires_operator": True, "bookable": True, "rate": Decimal("1000.00")}
        )
        self.tractor = Resource.objects.create(code="T99", kind="tractor", equipment_type_id="tractor")
        self.rotavator = Resource.objects.create(code="R99", kind="rotavator", equipment_type_id="rotavator")
        self.op_res = Resource.objects.create(code="OP99", kind="operator", operator=self.operator_user)
        Machine.objects.create(resource=self.tractor)

    def _make_reserved_request(self, start_offset_hours=2, duration=120):
        start = timezone.now() + timedelta(hours=start_offset_hours)
        end = start + timedelta(minutes=duration)
        req = Request.objects.create(
            farmer=self.farmer, phone=self.farmer.phone, plot=self.plot, crop="wheat",
            channel="call", service="rotavator", desired=start, latest=end + timedelta(hours=4),
            duration=duration, travel=30, rate=Decimal("1000.00"), state="reserved",
        )
        for res in (self.tractor, self.rotavator, self.op_res):
            Slot.objects.create(
                resource=res, request=req,
                start=start - timedelta(minutes=30), end=end, reason="booking",
            )
        return req, start, end

    def _post_json(self, url, payload, key=None):
        return self.client.post(
            url,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY=str(key or uuid4()),
        )

    def test_farmer_detail_and_registration_review_ui(self):
        self.assertEqual(str(self.village), "Village 14, Indore")
        reg_user = User.objects.create_user("reg1", password="pw", is_active=True)
        app = FarmerRegistration.objects.create(
            reference=uuid4(), user=reg_user, name="Test1", phone="+911234567897",
            village=self.village, state="approved", farmer=self.farmer,
            reviewer=self.dispatcher, reviewed_at=timezone.now(),
        )
        self.client.force_login(self.dispatcher)

        detail = self.client.get(f"/board/farmers/{self.farmer.pk}/")
        self.assertContains(detail, "Anita Choudhary")
        self.assertContains(detail, "Canal Side Field")
        self.assertContains(detail, "erp-detail-grid")
        self.assertContains(detail, "Booking history")

        review = self.client.get(f"/board/farmer-registrations/{app.pk}/")
        self.assertContains(review, "Village 14, Indore")
        self.assertNotContains(review, "Village object (")
        self.assertContains(review, "No further review action is required")
        self.assertNotContains(review, "Save decision")

        pending_user = User.objects.create_user("reg2", password="pw", is_active=False)
        pending = FarmerRegistration.objects.create(
            reference=uuid4(), user=pending_user, name="Pending Farmer", phone="+911234567898",
            village=self.village, state="pending",
        )
        pending_page = self.client.get(f"/board/farmer-registrations/{pending.pk}/")
        self.assertContains(pending_page, "Village 14, Indore")
        self.assertContains(pending_page, "Save decision")
        self.assertContains(pending_page, "erp-checkbox-row")

    def test_equipment_dispatch_availability_status_overdue_and_return(self):
        req, _, end = self._make_reserved_request()

        # Operator cannot access dispatcher equipment tracking
        self.client.force_login(self.operator_user)
        self.assertEqual(self.client.get("/equipment/").status_code, 403)
        self.assertEqual(self._post_json("/equipment/dispatch/", {"request_id": req.pk, "resource_id": self.tractor.pk}).status_code, 403)

        # Dispatcher sees reserved unit awaiting dispatch
        self.client.force_login(self.dispatcher)
        page = self.client.get("/equipment/")
        self.assertContains(page, "T99")
        self.assertContains(page, "Reserved")
        self.assertNotIn(self.tractor.pk, unavailable([self.tractor.pk]))

        # Dispatch with idempotent replay
        key = uuid4()
        payload = {"request_id": req.pk, "resource_id": self.tractor.pk, "note": "Full tank"}
        r1 = self._post_json("/equipment/dispatch/", payload, key=key)
        r2 = self._post_json("/equipment/dispatch/", payload, key=key)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.json(), r2.json())
        self.assertEqual(EquipmentCustody.objects.count(), 1)
        custody = EquipmentCustody.objects.get()
        self.assertEqual(custody.status, "dispatched")
        self.assertEqual(custody.operator_id, self.operator_user.pk)

        # Availability blocks double-booking while dispatched/unreturned (even for another request)
        self.assertIn(self.tractor.pk, unavailable([self.tractor.pk]))
        self.assertNotIn(self.tractor.pk, unavailable([self.tractor.pk], exclude_request=req.pk))

        # Status update: dispatched -> in_use (and stale version rejected)
        stale = self._post_json(f"/equipment/{custody.pk}/status/", {"version": 99, "status": "in_use"})
        self.assertEqual(stale.status_code, 409)
        in_use = self._post_json(f"/equipment/{custody.pk}/status/", {"version": custody.version, "status": "in_use"})
        self.assertEqual(in_use.status_code, 200)
        custody.refresh_from_db()
        self.assertEqual(custody.status, "in_use")

        # Overdue detection
        custody.expected_return_at = timezone.now() - timedelta(hours=1)
        custody.save(update_fields=["expected_return_at"])
        overdue_page = self.client.get("/equipment/?status=overdue")
        self.assertContains(overdue_page, "Overdue / Not Returned")
        self.assertContains(overdue_page, "T99")

        # Return equipment -> history recorded & becomes available again
        ret = self._post_json(f"/equipment/{custody.pk}/return/", {"version": custody.version, "note": "Clean"})
        self.assertEqual(ret.status_code, 200)
        custody.refresh_from_db()
        self.assertEqual(custody.status, "returned")
        self.assertIsNotNone(custody.returned_at)
        self.assertEqual(custody.returned_by_id, self.dispatcher.pk)
        self.assertEqual(custody.return_note, "Clean")
        self.assertNotIn(self.tractor.pk, unavailable([self.tractor.pk]))

        history_page = self.client.get("/equipment/?status=returned")
        self.assertContains(history_page, "Returned")
        self.assertContains(history_page, "Clean")

    def test_tool_return_releases_booking_slot(self):
        EquipmentType.objects.get_or_create(
            code="tool", defaults={"name": "Tool", "behavior": "tool", "position": 6, "requires_tractor": False, "requires_operator": False, "bookable": True, "rate": Decimal("300.00")}
        )
        tool = Resource.objects.create(code="SPR99", kind="tool", equipment_type_id="tool")
        now = timezone.now()
        req = Request.objects.create(
            farmer=self.farmer, phone=self.farmer.phone, channel="call", service="tool",
            tool_type="SPR", desired=now - timedelta(hours=1), latest=now + timedelta(days=3),
            duration=2880, travel=0, rate=Decimal("300.00"), state="reserved",
        )
        slot = Slot.objects.create(
            resource=tool, request=req, start=now - timedelta(hours=1), end=now + timedelta(days=2), reason="booking",
        )
        due = (timezone.localdate(now) + timedelta(days=1)).isoformat()
        loan_res = checkout(
            actor_id=self.dispatcher.pk, request_id=req.pk, token=uuid4(),
            payload={"condition": "Good", "due": due, "deposit": "1000.00"},
        )
        return_tool(
            actor_id=self.dispatcher.pk, loan_id=loan_res["id"], token=uuid4(),
            payload={"condition": "Good", "damage": "0.00"},
        )
        slot.refresh_from_db()
        self.assertIsNotNone(slot.released)

    def test_facility_availability_checks_current_time(self):
        from desk.equipment import tracking_context

        # Future booking (+2h): free right now in facility availability, awaiting dispatch in pending_dispatch
        future_req, _, _ = self._make_reserved_request(start_offset_hours=2)
        ctx = tracking_context()
        by_code = {row["code"]: row for row in ctx["fleet_status"]}
        self.assertEqual(by_code["T99"]["status"], "available")
        self.assertIn(f"#{future_req.pk}", by_code["T99"]["note"])

        # Active-now booking (-30m to +90m): marked reserved right now in facility availability
        now_tractor = Resource.objects.create(code="T100", kind="tractor", equipment_type_id="tractor")
        now_req = Request.objects.create(
            farmer=self.farmer, phone=self.farmer.phone, plot=self.plot, crop="wheat",
            channel="call", service="tractor", desired=timezone.now(),
            latest=timezone.now() + timedelta(hours=3), duration=90, travel=30,
            rate=Decimal("800.00"), state="reserved",
        )
        Slot.objects.create(
            resource=now_tractor, request=now_req,
            start=timezone.now() - timedelta(minutes=30),
            end=timezone.now() + timedelta(minutes=90),
            reason="booking",
        )
        ctx_now = tracking_context()
        by_code_now = {row["code"]: row for row in ctx_now["fleet_status"]}
        self.assertEqual(by_code_now["T100"]["status"], "reserved")
        self.assertIn("Booked", by_code_now["T100"]["note"])
        self.assertEqual(by_code_now["T99"]["status"], "available")
