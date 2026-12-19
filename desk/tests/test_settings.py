from secrets import token_urlsafe
from uuid import uuid4

from django.contrib.auth.models import User

from desk.models import Event, Resource
from .dispatch import DispatchCase


class SettingsTests(DispatchCase):
    def setUp(self):
        super().setUp()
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
        self.assertTrue(user.check_password(self.new["password"]))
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
