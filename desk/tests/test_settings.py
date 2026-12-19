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
