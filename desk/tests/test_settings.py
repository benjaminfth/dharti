from secrets import token_urlsafe
from uuid import uuid4

from django.contrib.auth.models import User
from django.test import TestCase

from desk.models import EquipmentType, Event, Request, Resource, Slot
from .dispatch import DispatchCase


class SettingsTests(DispatchCase):
    def setUp(self):
        super().setUp()
        # TransactionTestCase flushes the data migration's rows between tests.
        for code, name, position in (("tractor", "Tractor", 10), ("rotavator", "Rotavator", 20),
                                     ("tool", "Tool", 60)):
            EquipmentType.objects.get_or_create(code=code, defaults={
                "name": name, "behavior": code, "position": position,
                "requires_tractor": code == "rotavator", "requires_operator": code != "tool",
            })
        self.client.force_login(self.owner)
        self.new = {"username": "sample", "name": "Test operator", "code": "OP15",
                    "phone": "", "role": "F", "password": token_urlsafe(18)}

    def test_create_operator(self):
        path = "/settings/employees/"
        key = uuid4()
        ack = self.post(path, self.new, key).json()
        self.assertEqual(ack["status"], "created")
        self.assertEqual(self.post(path, self.new, key).json(), ack)
        self.assertEqual(self.post(path, self.new).status_code, 409)
        user = User.objects.get(pk=ack["id"])
        self.assertFalse(user.has_usable_password())
        self.assertEqual(Resource.objects.get(operator=user).code, "OP15")
        self.assertEqual(Event.objects.count(), 1)
        result = self.client.get("/api/settings/")
        self.assertEqual(len(result.json()["employees"]), 14)
        self.assertNotContains(result, self.new["password"])
        self.assertNotContains(result, user.password)
        self.client.force_login(self.staff)
        self.assertEqual(set(self.client.get("/api/settings/").json()), {"operators", "leave"})
        self.assertEqual(self.post(path, self.new).status_code, 403)
        self.client.force_login(user)
        self.assertEqual(self.client.get("/api/settings/").status_code, 403)

    def test_protect_accounts_and_work(self):
        change = {"version": 1, "name": "Sample", "phone": "", "active": False, "role": "D"}
        def save(user, **values):
            return self.post(f"/settings/employees/{user.pk}/", {**change, **values})
        self.assertEqual(save(self.owner).status_code, 409)
        self.assertEqual(save(self.staff).status_code, 200)
        self.assertEqual(save(self.staff).json()["code"], "stale_version")
        self.assertEqual(save(self.staff, version=2, role="F", active=True).status_code, 200)
        self.assertTrue(Resource.objects.get(operator=self.staff).active)
        self.assertEqual(self.reserve().status_code, 200)
        operator = User.objects.get(username="operator01")
        self.assertEqual(save(operator).json()["code"], "slot_taken")
        operator.refresh_from_db()
        self.assertTrue(operator.is_active)

    def test_dispatch_leave(self):
        from datetime import timedelta
        from django.utils import timezone
        self.client.force_login(self.staff)
        start = timezone.now() + timedelta(days=3)
        payload = {"id": 26, "start": start.isoformat(), "end": (start + timedelta(hours=8)).isoformat()}
        url = "/settings/leave/"
        self.assertEqual(self.post(url, {**payload, "id": 1}).status_code, 404)
        pk = self.post(url, payload).json()["id"]
        self.assertEqual(self.post(url, payload).status_code, 409)
        release = f"{url}{pk}/release/"
        self.assertEqual(self.post(release, {"version": 1}).status_code, 200)
        self.assertEqual(self.post(release, {"version": 1}).status_code, 409)

    def test_equipment(self):
        path = "/settings/resources/"
        self.assertEqual(self.post(path, {"code": "T001", "kind": "tool"}).status_code, 422)
        pk = self.post(path, {"code": "SPR77", "kind": "tool"}).json()["id"]
        disable = {"version": 1, "active": False}
        self.assertEqual(self.post(f"{path}{pk}/", disable).status_code, 200)
        self.assertEqual(self.post(f"{path}26/", disable).status_code, 404)
        self.assertEqual(self.reserve().status_code, 200)
        self.assertEqual(self.post(f"{path}1/", disable).status_code, 409)

    def test_equipment_type_is_configured_and_replayed(self):
        path = "/settings/equipment-types/"
        kind = {"code": "demo-tractor", "name": "Demo tractor", "behavior": "tractor", "position": 1}
        self.assertEqual(self.post(path, {**kind, "behavior": "power-tiller"}).status_code, 400)
        self.assertEqual(self.post(path, {k: v for k, v in kind.items() if k != "behavior"}).status_code, 400)
        self.assertEqual(self.post(path, {**kind, "code": "operator"}).status_code, 400)
        key = uuid4()
        ack = self.post(path, kind, key).json()
        self.assertEqual(self.post(path, kind, key).json(), ack)
        self.assertEqual(self.post(path, {**kind, "name": "Different"}, key).status_code, 409)
        self.assertEqual(self.post(path, kind).json()["code"], "duplicate_reference")
        self.assertEqual(Event.objects.filter(action="create_equipment_type").count(), 1)
        self.assertEqual(self.client.get("/api/settings/").json()["equipment_types"][0]["code"], kind["code"])
        unit = self.post("/settings/resources/", {"code": "TEST-01", "kind": kind["code"]}).json()["id"]
        board = f"/api/board/?day={self.start.date()}&equipment_type={kind['code']}"
        item, = self.client.get(board).json()["items"]
        self.assertEqual((item["id"], item["kind"], item["equipment_type"]), (unit, "tractor", kind["code"]))
        self.assertEqual(self.reserve(resources=[unit, 12, 26]).status_code, 200)
        self.assertTrue(Slot.objects.filter(request=self.row, resource_id=unit, released=None).exists())

    def test_equipment_type_rename_deactivation_and_history(self):
        row = EquipmentType.objects.get(code="rotavator")
        path = f"/settings/equipment-types/{row.pk}/"
        change = {"name": "Demo cultivator", "position": 1, "active": True, "version": row.version}
        self.assertEqual(self.reserve().status_code, 200)
        resource_ids = list(Slot.objects.filter(request=self.row).values_list("resource_id", flat=True))
        self.assertEqual(self.post(path, change).status_code, 200)
        self.assertEqual(self.post(path, change).json()["code"], "stale_version")
        self.row.refresh_from_db()
        self.assertEqual((self.row.service, self.row.rate, self.row.state), ("rotavator", 1000, "reserved"))
        self.assertCountEqual(Slot.objects.filter(request=self.row).values_list("resource_id", flat=True),
                              resource_ids)

        deactivate = {**change, "version": 2, "active": False}
        result = self.post(path, deactivate)
        self.assertEqual(result.json()["code"], "slot_taken")
        self.assertIn("move or cancel", result.json()["message"])
        self.assertEqual(self.post("/requests/41/cancel/", {"version": self.row.version,
                                                           "reason": "Synthetic"}).status_code, 200)
        self.assertEqual(self.post(path, deactivate).status_code, 200)
        self.assertEqual(self.post("/settings/resources/", {"code": "TEST-02", "kind": "rotavator"}).status_code, 422)
        snapshot = self.client.get("/api/settings/").json()
        self.assertIn(12, [unit["id"] for unit in snapshot["resources"]])
        self.assertEqual(snapshot["equipment_types"][0]["name"], change["name"])
        board = self.client.get(f"/api/board/?day={self.start.date()}&equipment_type=rotavator").json()
        self.assertEqual({unit["status"] for unit in board["items"]}, {"inactive"})
        new_request = Request.objects.create(
            farmer=self.row.farmer, plot=self.row.plot, phone=self.row.phone, crop=self.row.crop,
            channel="call", service=self.row.service, rate=self.row.rate, desired=self.start,
            latest=self.row.latest, duration=self.row.duration, travel=self.row.travel, state="queued")
        rejected = self.post(f"/requests/{new_request.pk}/reserve/", {
            "version": new_request.version, "resources": self.ids, "start": self.start.isoformat()})
        self.assertEqual(rejected.json()["code"], "slot_taken")

    def test_equipment_type_requires_owner_and_csrf(self):
        from django.test import Client

        path = "/settings/equipment-types/"
        kind = {"code": "demo-drill", "name": "Demo drill", "behavior": "drill", "position": 1}
        self.client.force_login(self.staff)
        self.assertEqual(self.post(path, kind).status_code, 403)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.post(path, kind, content_type="application/json",
                                     headers={"Idempotency-Key": str(uuid4())}).status_code, 403)

    def test_standalone_tractor_rotavator_drill_bundles(self):
        from datetime import timedelta
        from decimal import Decimal
        EquipmentType.objects.create(code="drill", name="Seed drill", behavior="drill", position=30)
        self.assertEqual(self.post("/settings/equipment-types/", {
            "code": "bad-tractor", "name": "Bad", "behavior": "tractor",
            "position": 5, "requires_tractor": True,
        }).status_code, 422)

        tractor = EquipmentType.objects.get(code="tractor")
        rotavator = EquipmentType.objects.get(code="rotavator")
        drill = EquipmentType.objects.get(code="drill")

        self.assertEqual(self.post(f"/settings/equipment-types/{tractor.pk}/", {
            "version": tractor.version, "name": "Tractor", "position": 10, "active": True,
            "bookable": True, "requires_tractor": False, "requires_operator": False, "rate": "750.00",
        }).status_code, 200)
        self.assertEqual(self.post(f"/settings/equipment-types/{rotavator.pk}/", {
            "version": rotavator.version, "name": "Rotavator", "position": 20, "active": True,
            "bookable": True, "requires_tractor": False, "requires_operator": False, "rate": "",
        }).status_code, 200)
        self.assertEqual(self.post(f"/settings/equipment-types/{drill.pk}/", {
            "version": drill.version, "name": "Seed drill", "position": 30, "active": True,
            "bookable": True, "requires_tractor": False, "requires_operator": False, "rate": "",
        }).status_code, 200)

        self.client.force_login(self.staff)
        board = self.client.get(f"/api/board/?day={self.start.date()}").json()
        self.assertEqual(board["bundles"]["tractor"], ["tractor"])
        self.assertEqual(board["bundles"]["rotavator"], ["rotavator"])
        self.assertEqual(board["bundles"]["drill"], ["drill"])

        tractor_unit = Resource.objects.filter(kind="tractor").first().pk
        rotavator_unit = Resource.objects.filter(kind="rotavator").first().pk
        drill_unit = Resource.objects.filter(kind="drill").first().pk

        for offset, (service, unit_id, expected_rate) in enumerate([
            ("tractor", tractor_unit, Decimal("750.00")),
            ("rotavator", rotavator_unit, Decimal("1000.00")),
            ("drill", drill_unit, Decimal("900.00")),
        ], start=10):
            lead = self.post("/leads/", {"channel": "call", "phone": self.row.phone}).json()["id"]
            window_start = self.start + timedelta(days=offset)
            self.assertEqual(self.post(f"/requests/{lead}/queue/", {
                "version": 1, "farmer": self.row.farmer_id, "plot": self.row.plot_id,
                "crop": "soybean", "service": service, "desired": window_start.isoformat(),
                "latest": (window_start + timedelta(hours=4)).isoformat(),
                "duration": 60, "travel": 30,
            }).status_code, 200)
            self.assertEqual(Request.objects.get(pk=lead).rate, expected_rate)
            self.assertEqual(self.post(f"/requests/{lead}/reserve/", {
                "version": 2, "start": window_start.isoformat(), "resources": [unit_id],
            }).status_code, 200)
            self.assertEqual(Slot.objects.filter(request_id=lead, released=None).count(), 1)

    def test_village_snapshots(self):
        from desk.models import Plot
        path = "/settings/villages/"
        data = {"district": "Indore", "name": "New village", "factor": ""}
        self.assertEqual(self.post(path, data).status_code, 200)
        self.assertEqual(self.post(path, data).status_code, 409)
        plot = Plot.objects.get(pk=1)
        self.assertEqual(self.post(path+"1/", {"version": 1, "factor": "0.50"}).status_code, 200)
        self.assertEqual(Plot.objects.get(pk=1).acres, plot.acres)

    def test_new_rates_only(self):
        from desk.models import Request
        path = "/settings/business/"
        data = self.client.get("/api/settings/").json()["business"]
        self.assertEqual(self.post(path, {**data, "rotavator": "0.00"}).status_code, 422)
        self.assertEqual(self.post(path, {**data, "rotavator": "1250.00"}).status_code, 200)
        self.assertEqual(self.post(path, data).status_code, 409)
        pk = self.post("/leads/", {"channel": "call", "phone": self.row.phone}).json()["id"]
        payload = {"version": 1, "farmer": self.row.farmer_id, "plot": self.row.plot_id,
                   "crop": "soybean", "service": "rotavator", "desired": self.start.isoformat(),
                   "latest": self.row.latest.isoformat(), "duration": 120, "travel": 30}
        self.assertEqual(self.post(f"/requests/{pk}/queue/", payload).status_code, 200)
        self.assertEqual(Request.objects.get(pk=pk).rate, 1250)
        self.row.refresh_from_db()
        self.assertEqual(self.row.rate, 1000)

    def test_audit_scope_and_pagination(self):
        Event.objects.bulk_create([Event(actor=self.owner, action="sample", subject="unit:1",
                                        digest="private", token=uuid4(), result={"id": i, "status": "ok"})
                                   for i in range(1, 27)])
        first = self.client.get("/api/settings/").json()
        self.assertTrue(first["more"])
        self.assertEqual(len(first["audit"]), 25)
        self.assertNotIn("digest", first["audit"][0])
        last = self.client.get("/api/settings/?page=2").json()
        self.assertFalse(last["more"])
        self.assertLess(last["audit"][0]["id"], first["audit"][-1]["id"])
        self.client.force_login(self.staff)
        self.assertNotIn("audit", self.client.get("/api/settings/").json())

    def test_password_setup_reset_and_session_revocation(self):
        from django.test import Client
        from urllib.parse import urlencode

        client = Client(enforce_csrf_checks=True)
        path = "/settings/employees/"
        pk = self.post(path, self.new).json()["id"]
        username = self.new["username"]
        temp = self.new["password"]
        self.assertFalse(client.login(username=username, password=temp))

        def rotate(current, password):
            page = client.get("/password/")
            return client.post("/password/", urlencode({
                "token": page.context["token"], "username": username, "current": current,
                "password": password, "confirmation": password,
                "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
            }), content_type="application/x-www-form-urlencoded")

        password = token_urlsafe(20)
        self.assertEqual(rotate(temp, password).status_code, 302)
        self.assertEqual(rotate(temp, token_urlsafe(18)).status_code, 200)
        self.assertTrue(client.login(username=username, password=password))
        self.assertEqual(client.get("/work/").status_code, 200)
        change = {"version": 2, "active": True, "role": "M", "name": "Employee", "phone": ""}
        self.assertEqual(self.post(f"{path}{pk}/", change).status_code, 200)
        self.assertEqual(client.get("/fleet/").status_code, 401)
        self.assertTrue(client.login(username=username, password=password))
        reset = {"version": 3, "password": token_urlsafe(20)}
        self.assertEqual(self.post(f"{path}{pk}/reset/", reset).status_code, 200)
        self.assertEqual(client.get("/fleet/").status_code, 401)
        self.assertFalse(client.login(username=username, password=password))
        self.assertFalse(client.login(username=username, password=reset["password"]))
        self.assertEqual(rotate(reset["password"], token_urlsafe(18)).status_code, 302)
        self.assertNotIn(password, str(list(Event.objects.values())))


class BootstrapTests(TestCase):
    def test_initial_owner_only_once(self):
        from io import StringIO
        from unittest.mock import patch
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from desk.models import Gate

        Gate.objects.get_or_create(pk=1, defaults={"label": "test"})
        secret = token_urlsafe(20)
        with patch("builtins.input", side_effect=["Example", "OWN01", "initial"]), patch(
                "shared.management.commands.create_owner.getpass", return_value=secret):
            call_command("create_owner", stdout=StringIO())
        owner = User.objects.get()
        self.assertFalse(owner.has_usable_password())
        self.assertEqual(owner.groups.get().name, "O")
        self.assertEqual(Event.objects.get().actor_id, owner.pk)
        with self.assertRaises(CommandError):
            call_command("create_owner", stdout=StringIO())

    def test_bootstrap_refuses_existing_accounts(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        User.objects.create_user(username="existing")
        with self.assertRaises(CommandError):
            call_command("create_owner")


class EmployeeDeleteAndActiveRequestsTests(DispatchCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner)

    def test_delete_unused_employee_and_block_self_or_history(self):
        created = self.post("/settings/employees/", {
            "username": "temp_op", "name": "Temp Operator", "code": "OP99",
            "phone": "+919800000099", "role": "F", "password": "StrongTempPassword!99",
        })
        self.assertEqual(created.status_code, 200)
        emp_id = created.json()["id"]

        # Self-delete blocked
        self.assertEqual(self.post(f"/settings/employees/{self.owner.pk}/delete/", {"version": 1}).status_code, 409)

        # Clean unused employee deletes safely
        deleted = self.post(f"/settings/employees/{emp_id}/delete/", {"version": 1})
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(User.objects.filter(pk=emp_id).exists())

        # Employee with audit Event history cannot be deleted (must disable instead)
        Event.objects.create(actor=self.staff, token=uuid4(), digest="d", action="noop", subject="s:1", result={"id": 1})
        blocked = self.post(f"/settings/employees/{self.staff.pk}/delete/", {"version": 1})
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(blocked.json()["code"], "has_history")
        self.assertTrue(User.objects.filter(pk=self.staff.pk).exists())

    def test_inbox_active_separates_completed_and_cancelled(self):
        done_req = Request.objects.create(
            farmer=self.row.farmer, plot=self.row.plot, phone=self.row.phone, crop=self.row.crop,
            channel="call", service=self.row.service, rate=self.row.rate, desired=self.start,
            latest=self.row.latest, duration=self.row.duration, travel=self.row.travel, state="done",
        )
        cancelled_req = Request.objects.create(
            farmer=self.row.farmer, plot=self.row.plot, phone=self.row.phone, crop=self.row.crop,
            channel="call", service=self.row.service, rate=self.row.rate, desired=self.start,
            latest=self.row.latest, duration=self.row.duration, travel=self.row.travel, state="cancelled",
        )
        active_ids = [r["id"] for r in self.client.get("/api/desk/?state=active&q=Ram&sort=-id").json()["items"]]
        done_ids = [r["id"] for r in self.client.get("/api/desk/?state=done&q=Ram&sort=-id").json()["items"]]
        self.assertIn(self.row.pk, active_ids)
        self.assertNotIn(done_req.pk, active_ids)
        self.assertNotIn(cancelled_req.pk, active_ids)
        self.assertEqual(done_ids, [done_req.pk])

    def test_custom_equipment_type_quote_posting_and_billing(self):
        from datetime import timedelta
        from decimal import Decimal
        from django.db import transaction
        from desk.farmer_billing import invoice_data
        from field.models import Job, Machine
        from ledger.models import Charge
        from ledger.posting import post_work
        from ledger.pricing import work_quote

        EquipmentType.objects.get_or_create(
            code="tractor", defaults={"name": "Tractor", "behavior": "tractor", "position": 10, "requires_operator": False}
        )
        created = self.post("/settings/equipment-types/", {
            "code": "a1", "name": "Just Tractor", "behavior": "tractor", "position": 15,
            "bookable": True, "requires_tractor": False, "requires_operator": True, "rate": "1500.00",
        })
        self.assertEqual(created.status_code, 200)

        lead = self.post("/leads/", {"channel": "call", "phone": self.row.phone}).json()["id"]
        window_start = self.start + timedelta(days=20)
        self.assertEqual(self.post(f"/requests/{lead}/queue/", {
            "version": 1, "farmer": self.row.farmer_id, "plot": self.row.plot_id,
            "crop": "soybean", "service": "a1", "desired": window_start.isoformat(),
            "latest": (window_start + timedelta(hours=4)).isoformat(),
            "duration": 60, "travel": 30,
        }).status_code, 200)
        booking = Request.objects.get(pk=lead)
        self.assertEqual(booking.rate, Decimal("1500.00"))

        quote = work_quote(
            initial=Decimal("10"), final=Decimal("13"), idle=Decimal("1"),
            acres=Decimal("2"), service=booking.service, rate=booking.rate,
        )
        self.assertEqual(quote, {
            "quantity": "2.000000", "unit": "hour", "rate": "1500.00", "amount": "3000.00",
        })

        tractor = Resource.objects.filter(kind="tractor").first()
        machine, _ = Machine.objects.get_or_create(resource=tractor)
        op_user = User.objects.create_user("custom-op")
        from django.contrib.auth.models import Group
        op_user.groups.add(Group.objects.get_or_create(name="F")[0])
        booking.state = "running"
        booking.save(update_fields=["state"])
        job = Job.objects.create(
            request=booking, operator=op_user, machine=machine,
            start=window_start, initial=Decimal("10"), state="running",
        )
        self.client.force_login(op_user)
        http_quote = self.post(f"/jobs/{job.pk}/quote/", {"final": "13", "idle": "1", "acres": "2"})
        self.assertEqual(http_quote.status_code, 200)
        self.assertEqual(http_quote.json(), {"job": job.pk, **quote})

        booking.state = "done"
        booking.save(update_fields=["state"])
        end_at = window_start + timedelta(hours=2)
        job.end = end_at
        job.final = Decimal("13")
        job.idle = Decimal("1")
        job.acres = Decimal("2")
        job.assent = end_at
        job.photo = b"jpeg"
        job.state = "signed"
        job.save()
        with transaction.atomic():
            post_work(job)
        charge = Charge.objects.get(request=booking)
        self.assertEqual((charge.unit, charge.rate, charge.amount), ("hour", Decimal("1500.00"), Decimal("3000.00")))

        inv = invoice_data(charge)
        self.assertEqual((inv["description"], inv["unit"], inv["total"]), ("Just Tractor", "hour", Decimal("3000.00")))

        self.client.force_login(self.owner)
        stmt = self.client.get(f"/api/farmers/{booking.farmer_id}/bill/").json()["items"]
        self.assertTrue(any(item["description"] == "Just Tractor" and item["amount"] == "3000.00" for item in stmt))
        html_stmt = self.client.get(f"/farmers/{booking.farmer_id}/bill/")
        self.assertContains(html_stmt, "Just Tractor")
        self.assertContains(html_stmt, "3000.00")
