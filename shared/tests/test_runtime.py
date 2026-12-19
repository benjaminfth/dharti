from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.parse import urlencode
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.db import connections
from django.test import Client, TestCase, TransactionTestCase, override_settings

from desk.models import Event, Gate
from shared.commands import execute
from shared.errors import Problem


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SessionTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.staff = User.objects.create_user("sample", password="test-only")
        self.staff.groups.add(Group.objects.create(name="F"))
        self.client.get("/login/")
        self.token = self.client.cookies["csrftoken"].value

    def sign_in(self, **extra):
        data = {"username": "sample", "password": "test-only", **extra}
        return self.client.post("/login/", urlencode(data),
                                content_type="application/x-www-form-urlencoded",
                                HTTP_X_CSRFTOKEN=self.token)

    def test_sign_in_scope_and_logout(self):
        self.assertEqual(self.client.get("/work/").status_code, 401)
        self.assertEqual(self.client.post("/login/").json()["code"], "csrf")
        self.assertContains(self.sign_in(password="wrong"), "Sign-in failed")
        self.assertEqual(self.sign_in(role="O").status_code, 400)
        self.assertRedirects(self.sign_in(), "/work/")
        response = self.client.get("/work/")
        self.assertContains(response, "sample")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(self.client.get("/owner/").status_code, 403)
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertEqual(self.client.post("/logout/", HTTP_X_CSRFTOKEN=self.token).status_code, 403)
        token = self.client.cookies["csrftoken"].value
        self.assertRedirects(self.client.post("/logout/", HTTP_X_CSRFTOKEN=token), "/login/")
        self.assertEqual(self.client.get("/work/").status_code, 401)

    def test_role_changes(self):
        self.staff.groups.clear()
        self.assertEqual(self.sign_in().status_code, 403)
        self.staff.groups.add(Group.objects.create(name="O"))
        self.assertRedirects(self.sign_in(), "/owner/")
        self.staff.groups.add(Group.objects.get(name="F"))
        self.assertEqual(self.client.get("/owner/").status_code, 403)

    def test_staff_login_destinations(self):
        for role, path in [("D", "/board/"), ("O", "/owner/"), ("F", "/work/"), ("M", "/fleet/")]:
            with self.subTest(role=role):
                self.staff.groups.set([Group.objects.get_or_create(name=role)[0]])
                self.assertRedirects(self.sign_in(), path, fetch_redirect_response=False)
                self.client.logout()
                self.client.get("/login/")
                self.token = self.client.cookies["csrftoken"].value

    def test_health(self):
        Gate.objects.get_or_create(pk=1, defaults={"label": "business"})
        self.assertEqual(self.client.get("/health/").json(), {"ok": True})
        Gate.objects.all().delete()
        self.assertEqual(self.client.get("/health/").status_code, 503)


class CommandTests(TransactionTestCase):
    def setUp(self):
        Gate.objects.get_or_create(pk=1, defaults={"label": "business"})
        self.actor = User.objects.create_user("sample")
        self.actor.groups.add(Group.objects.create(name="D"))
        self.args = dict(actor_id=self.actor.pk, roles="DO", action="test", subject="test:1",
                         token=uuid4(), payload={"version": 1}, scope=lambda actor: actor,
                         apply=lambda actor, target: (Group.objects.create(name="effect").pk, "ok"))

    def test_concurrent_replay(self):
        barrier = Barrier(2)

        def run():
            try:
                barrier.wait(timeout=5)
                return execute(**self.args)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: run(), range(2)))
        self.assertEqual(results[0], results[1])
        self.assertEqual(Event.objects.count(), 1)
        self.assertEqual(Group.objects.filter(name="effect").count(), 1)
        self.assertEqual(Event.objects.get().pk, results[0]["event"])

    def test_replay_rechecks_authorization_and_digest(self):
        execute(**self.args)
        for changes, status in [
            ({"payload": {"version": 2}}, 409), ({"subject": "test:2"}, 409),
            ({"scope": lambda actor: None}, 404), ({"token": None}, 400),
        ]:
            with self.assertRaises(Problem) as caught:
                execute(**{**self.args, **changes})
            self.assertEqual(caught.exception.status, status)
        self.actor.groups.clear()
        with self.assertRaisesRegex(Problem, "forbidden"):
            execute(**self.args)
        self.actor.is_active = False
        self.actor.save()
        with self.assertRaisesRegex(Problem, "login_required"):
            execute(**self.args)

    def test_rollback_and_missing_gate(self):
        def fail(actor, target):
            Group.objects.create(name="effect")
            raise RuntimeError("abort")

        with self.assertRaises(RuntimeError):
            execute(**{**self.args, "apply": fail})
        Gate.objects.all().delete()
        with self.assertRaisesRegex(Problem, "gate_missing"):
            execute(**self.args)
        self.assertFalse(Group.objects.filter(name="effect").exists())
        self.assertFalse(Event.objects.exists())
