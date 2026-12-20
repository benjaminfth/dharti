import json
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings
from django.utils import timezone

from desk.models import (
    EquipmentType,
    Farmer,
    Plot,
    Request,
    Resource,
    Slot,
    Village,
)
from field.fleet import report as report_fault
from field.fleet_services import (
    affected_bookings_for_machine,
    machine_detail_context,
    stock_status,
    sync_alerts,
)
from field.maintenance import move_part
from field.models import (
    Fill,
    Job,
    Machine,
    MaintenanceAlert,
    MaintenanceOrder,
    MeterLog,
    Part,
    RepairExpense,
    Service,
)
from ledger.models import Charge, Receipt, Wage


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class FleetManagementTests(TestCase):
    def setUp(self):
        self.village = Village.objects.create(name="Sanwer", district="Indore", factor=1)
        self.owner = User.objects.create_user("fm_owner", password="pw")
        self.owner.groups.add(Group.objects.get_or_create(name="O")[0])
        self.dispatcher = User.objects.create_user("fm_disp", password="pw")
        self.dispatcher.groups.add(Group.objects.get_or_create(name="D")[0])
        self.mechanic = User.objects.create_user("fm_mech", password="pw")
        self.mechanic.groups.add(Group.objects.get_or_create(name="M")[0])
        self.operator = User.objects.create_user("fm_op", password="pw")
        self.operator.groups.add(Group.objects.get_or_create(name="F")[0])
        self.farmer_user = User.objects.create_user("fm_farmer", password="pw")
        self.farmer_user.groups.add(Group.objects.get_or_create(name="Farmer")[0])

        self.farmer = Farmer.objects.create(
            name="Mohan", phone="+919826099001", village=self.village, user=self.farmer_user
        )
        self.plot = Plot.objects.create(
            farmer=self.farmer, village=self.village, label="Main Plot",
            original=Decimal("5"), unit="acre", factor=Decimal("1"), acres=Decimal("5"),
        )
        EquipmentType.objects.get_or_create(
            code="tractor",
            defaults={"name": "Tractor", "behavior": "tractor", "position": 1, "requires_tractor": False, "requires_operator": True, "bookable": True, "rate": Decimal("1000.00")},
        )
        EquipmentType.objects.get_or_create(
            code="combine",
            defaults={"name": "Combine", "behavior": "combine", "position": 2, "requires_tractor": False, "requires_operator": True, "bookable": True, "rate": Decimal("2000.00")},
        )
        self.tractor_res = Resource.objects.create(code="T77", kind="tractor")
        self.tractor = Machine.objects.create(resource=self.tractor_res, meter=Decimal("1240"))
        self.harvester_res = Resource.objects.create(code="C77", kind="combine")
        self.harvester = Machine.objects.create(resource=self.harvester_res, meter=Decimal("500"))
        self.alt_harvester_res = Resource.objects.create(code="C78", kind="combine")
        self.alt_harvester = Machine.objects.create(resource=self.alt_harvester_res, meter=Decimal("300"))
        self.op_res = Resource.objects.create(code="OP77", kind="operator", operator=self.operator)

    def _post(self, url, payload, key=None):
        return self.client.post(
            url, data=json.dumps(payload), content_type="application/json",
            HTTP_IDEMPOTENCY_KEY=str(key or uuid4()),
        )

    def test_scenario_a_and_e_hours_fuel_revenue_and_contribution(self):
        # Scenario A + E combined:
        # 1240 -> 1244 h, 1 h idle -> 3 billable h @ 1000 = 3000 revenue
        # Diesel = 500, Wages = 600, Maintenance = 400 -> Total cost = 1500, Contribution = 1500 (50%)
        now = timezone.now()
        req = Request.objects.create(
            farmer=self.farmer, phone=self.farmer.phone, plot=self.plot, crop="wheat",
            channel="call", service="tractor", desired=now - timedelta(hours=4),
            latest=now + timedelta(hours=4), duration=240, travel=30,
            rate=Decimal("1000.00"), state="done",
        )
        job = Job.objects.create(
            request=req, operator=self.operator, machine=self.tractor,
            start=now - timedelta(hours=4), end=now,
            initial=Decimal("1240"), final=Decimal("1244"), idle=Decimal("1"),
            acres=Decimal("3"), state="signed", assent=now, photo=b"jpeg",
        )
        self.tractor.meter = Decimal("1244")
        self.tractor.save(update_fields=["meter"])
        charge = Charge.objects.create(
            request=req, job=job, machine=self.tractor, village=self.village,
            quantity=Decimal("3"), rate=Decimal("1000.00"), amount=Decimal("3000.00"), unit="hour",
        )
        Wage.objects.create(job=job, hours=Decimal("4"), rate=Decimal("150.00"), amount=Decimal("600.00"))

        self.client.force_login(self.owner)
        f_res = self._post(f"/fleet/machines/{self.tractor.pk}/fuel/", {"litres": "5", "cost": "500.00", "note": "Morning refill"})
        self.assertEqual(f_res.status_code, 200)
        e_res = self._post(f"/fleet/machines/{self.tractor.pk}/expense/", {
            "description": "Routine service", "parts_cost": "250.00", "labour_cost": "150.00",
            "external_cost": "0.00", "other_cost": "0.00",
        })
        self.assertEqual(e_res.status_code, 200)

        # Partial payment changes collected cash, NOT earned revenue
        Receipt.objects.create(charge=charge, actor=self.owner, method="cash", amount=Decimal("1200.00"))

        ctx = machine_detail_context(self.tractor.pk)
        self.assertEqual(ctx["total_engine_hours"], Decimal("4"))
        self.assertEqual(ctx["total_downtime_hours"], Decimal("1"))
        self.assertEqual(ctx["total_productive_hours"], Decimal("3"))
        self.assertEqual(ctx["earned_revenue"], Decimal("3000.00"))
        self.assertEqual(ctx["collected_cash"], Decimal("1200.00"))
        self.assertEqual(ctx["outstanding"], Decimal("1800.00"))
        self.assertEqual(ctx["fuel_cost"], Decimal("500.00"))
        self.assertEqual(ctx["wages"], Decimal("600.00"))
        self.assertEqual(ctx["maintenance_total"], Decimal("400.00"))
        self.assertEqual(ctx["total_operating_cost"], Decimal("1500.00"))
        self.assertEqual(ctx["contribution"], Decimal("1500.00"))
        self.assertEqual(ctx["margin_pct"], Decimal("50.0"))

        # Manual meter correction audited
        m_res = self._post(f"/fleet/machines/{self.tractor.pk}/meter/", {"reading": "1245", "reason": "Calibration check"})
        self.assertEqual(m_res.status_code, 200)
        self.assertTrue(MeterLog.objects.filter(machine=self.tractor, source="manual", reason="Calibration check").exists())

        # Farmer blocked from internal fleet pages
        self.client.force_login(self.farmer_user)
        self.assertEqual(self.client.get("/fleet/overview/").status_code, 403)
        self.assertEqual(self.client.get(f"/fleet/machines/{self.tractor.pk}/").status_code, 403)
        self.assertEqual(self.client.get("/fleet/inventory/").status_code, 403)

    def test_scenario_b_preventive_maintenance_and_alerts(self):
        self.tractor.last_service_meter = Decimal("1250")
        self.tractor.interval = Decimal("250")
        self.tractor.due = Decimal("1500")
        self.tractor.meter = Decimal("1580")
        self.tractor.save()
        sync_alerts(self.tractor)
        overdue = MaintenanceAlert.objects.get(machine=self.tractor, active=True, kind="overdue")
        self.assertIn("80", overdue.detail)

        self.client.force_login(self.mechanic)
        start = (timezone.now() + timedelta(days=1)).isoformat()
        end = (timezone.now() + timedelta(days=1, hours=2)).isoformat()
        sched = self._post(f"/fleet/machines/{self.tractor.pk}/maintenance/", {
            "title": "250h service", "scheduled_start": start, "scheduled_end": end,
        })
        self.assertEqual(sched.status_code, 200)
        order = MaintenanceOrder.objects.get(pk=sched.json()["id"])

        comp = self._post(f"/fleet/maintenance/{order.pk}/action/", {
            "action": "complete", "version": order.version, "cost": "450.00", "completion_meter": "1580",
        })
        self.assertEqual(comp.status_code, 200)
        self.tractor.refresh_from_db()
        self.assertEqual(self.tractor.due, Decimal("1830"))
        self.assertFalse(MaintenanceAlert.objects.filter(machine=self.tractor, active=True, kind="overdue").exists())

    def test_scenario_c_breakdown_and_affected_bookings(self):
        now = timezone.now()
        reqs = []
        for i in range(3):
            start = now + timedelta(days=i + 1)
            r = Request.objects.create(
                farmer=self.farmer, phone=self.farmer.phone, plot=self.plot, crop="wheat",
                channel="call", service="combine", desired=start, latest=start + timedelta(hours=6),
                duration=120, travel=30, rate=Decimal("2000.00"), state="reserved",
            )
            Slot.objects.create(resource=self.harvester_res, request=r, start=start - timedelta(minutes=30), end=start + timedelta(hours=2), reason="booking")
            Slot.objects.create(resource=self.op_res, request=r, start=start - timedelta(minutes=30), end=start + timedelta(hours=2), reason="booking")
            reqs.append(r)

        report_fault(actor_id=self.mechanic.pk, machine_id=self.harvester.pk, token=uuid4(), payload={"detail": "Engine failure"})
        self.harvester.refresh_from_db()
        self.assertTrue(self.harvester.down)
        for r in reqs:
            r.refresh_from_db()
            self.assertEqual(r.state, "queued")
        affected = affected_bookings_for_machine(self.harvester)
        self.assertEqual(len(affected), 3)
        self.assertTrue(any(a["code"] == "C78" for a in affected[0]["alternatives"]))

    def test_scenario_d_spare_parts_low_stock_and_consumption(self):
        self.assertEqual(stock_status(0, 2), "out_of_stock")
        self.assertEqual(stock_status(2, 2), "low_stock")
        self.assertEqual(stock_status(3, 2), "in_stock")

        self.client.force_login(self.owner)
        p_res = self._post("/fleet/inventory/create/", {
            "sku": "BELT-99", "label": "Replacement belt", "minimum": 2,
            "opening_stock": 5, "unit_cost": "120.00",
        })
        self.assertEqual(p_res.status_code, 200)
        part = Part.objects.get(sku="BELT-99")

        svc = Service.objects.create(machine=self.tractor, reading=self.tractor.meter, cost=Decimal("0"), mechanic=self.mechanic)
        move_part(actor_id=self.mechanic.pk, part_id=part.pk, token=uuid4(), payload={"delta": -3, "reason": "Replaced belt", "service": svc.pk})

        page = self.client.get("/fleet/inventory/?status=low_stock")
        self.assertContains(page, "BELT-99")
        self.assertContains(page, "Low stock")

        # Oversell rejected
        bad = self._post(f"/parts/{part.pk}/move/", {"delta": -5, "reason": "Too many"})
        self.assertEqual(bad.status_code, 409)

        # Render all Fleet UI pages
        for url in ["/fleet/overview/", f"/fleet/machines/{self.tractor.pk}/", "/fleet/fuel/", "/fleet/inventory/", f"/fleet/inventory/{part.pk}/"]:
            self.assertEqual(self.client.get(url).status_code, 200)
