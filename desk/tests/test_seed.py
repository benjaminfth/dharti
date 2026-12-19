from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from os import environ
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from desk.models import Event, Farmer, Plot, Request, Resource, Slot, Village
from shared.commands import check_version, execute
from shared.errors import Problem


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SeedTests(TestCase):
    day = date(2027, 6, 12)

    def setUp(self):
        env = patch.dict(environ, DHARTI_ENV="demo", DEMO_MODE="true",
                         DEMO_PASSWORD="synthetic-password")
        env.start()
        self.addCleanup(env.stop)

    def seed(self, day=None):
        call_command("seed_demo", scenario="monsoon", day=day or self.day, stdout=StringIO())

    def test_reseed_preserves_all_rows(self):
        self.seed()
        models = [Village, Farmer, Plot, Resource, Request, Slot, User, Event]
        def snapshot():
            return [list(model.objects.order_by("pk").values()) for model in models]
        before = snapshot()
        self.seed()
        self.assertEqual(snapshot(), before)
        self.assertEqual(list(map(len, before)), [40, 1200, 21, 39, 81, 2, 13, 1])
        with self.assertRaises(CommandError):
            self.seed(self.day + timedelta(days=1))
        self.assertEqual(Request.objects.filter(deal__isnull=False).count(), 20)
        self.assertEqual(Request.objects.filter(service="tool").count(), 40)
        self.assertGreater(Request.objects.create(channel="missed", phone="+910000000001").pk, 81)

    def test_fixture_and_version(self):
        self.seed()
        item = Request.objects.get(pk=41)
        self.assertEqual((item.version, item.farmer.name, item.plot.village.name),
                         (2, "Ram", "Simrol"))
        self.assertEqual(item.plot.acres, Decimal("3.000000"))
        Village.objects.filter(pk=1).update(factor=Decimal("0.5"))
        item.plot.refresh_from_db()
        self.assertEqual(item.plot.acres, Decimal("3.000000"))
        self.assertEqual(list(Resource.objects.filter(pk__in=[1, 12, 26]).order_by("pk")
                              .values_list("kind", flat=True)), ["tractor", "rotavator", "operator"])
        self.assertEqual(Resource.objects.get(pk=26).operator.username, "operator01")
        for path, name in [("/work/", "operator01"), ("/owner/", "owner"),
                           ("/fleet/", "mechanic"), ("/board/", "dispatcher")]:
            response = self.client.post("/login/", f"username={name}&password=synthetic-password",
                                        content_type="application/x-www-form-urlencoded")
            self.assertRedirects(response, path)
            self.client.logout()

        def change(actor, target):
            check_version(target, 2)
            target.version += 1
            target.save(update_fields=["version"])
            return target.pk, target.state

        args = dict(actor_id=User.objects.get(username="dispatcher").pk, roles="DO",
                    token=uuid4(), action="test_version", subject="request:41",
                    payload={"version": 2}, scope=lambda actor: Request.objects.get(pk=41),
                    apply=change)
        first = execute(**args)
        self.assertEqual(execute(**args), first)
        with self.assertRaisesRegex(Problem, "stale_version"):
            execute(**{**args, "token": uuid4()})
        self.seed()
        self.assertEqual(Request.objects.get(pk=41).version, 3)

    def test_fail_closed(self):
        for override in [{"DHARTI_ENV": "production"}, {"DEMO_MODE": "false"}, {"DEMO_PASSWORD": ""}]:
            with patch.dict(environ, **override), self.assertRaises(CommandError):
                self.seed()
        User.objects.create_user("existing")
        with self.assertRaises(CommandError):
            self.seed()
        self.assertFalse(Event.objects.exists())
        self.assertFalse(Request.objects.exists())

    def test_database_guards(self):
        self.seed()
        for fields in ({"version": 0}, {"duration": 0}, {"travel": -1},
                       {"state": "bogus"}, {"tool_type": "SPR"}, {"plot": None}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Request.objects.filter(pk=41).update(**fields)
