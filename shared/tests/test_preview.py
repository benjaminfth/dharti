from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.utils import timezone

from desk.models import Event
from desk.tests.dispatch import DispatchCase
from field.models import Job, Machine
from shared.errors import Problem
from shared.flows import quote_inputs


class PreviewTests(DispatchCase):
    def test_scoped_terms_without_writes(self):
        from desk.tests.dispatch import assign_slots
        assign_slots()
        actor = User.objects.get(username="operator01")
        other = User.objects.get(username="operator02")
        self.row.state = "running"
        self.row.save()
        visit = Job.objects.create(operator=actor, request=self.row, initial=100,
                                   machine=Machine.objects.create(resource_id=1), start=self.start)
        values = {"final": "104", "idle": "1", "acres": "3"}
        terms = quote_inputs(actor, visit.pk, values)
        self.assertEqual(terms, {"initial": Decimal(100), "final": Decimal(104),
                                 "idle": Decimal(1), "acres": Decimal(3),
                                 "service": "rotavator", "rate": Decimal("1000.00")})
        for user, changes, expected in ((other, {}, 404), (self.owner, {}, 403),
                                        (actor, {"rate": "1.00"}, 400),
                                        (actor, {"idle": "4"}, 422)):
            with self.assertRaises(Problem) as raised:
                quote_inputs(user, visit.pk, {**values, **changes})
            self.assertEqual(raised.exception.status, expected)
        self.assertFalse(Event.objects.exists())
        visit.refresh_from_db()
        self.assertIsNone(visit.final)

    def test_expired_work_session(self):
        self.client.force_login(User.objects.get(username="operator01"))
        Session.objects.update(expire_date=timezone.now() - timedelta(seconds=1))
        for path in ("/api/work/", "/work/"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 401)
            self.assertIn("no-store", response["Cache-Control"])
