from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier

from django.contrib.auth.models import User
from django.db import connections
from django.test import TransactionTestCase, override_settings

from desk.models import Gate, Request
from desk.seed import seed_monsoon
from shared.errors import Problem


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class DispatchCase(TransactionTestCase):
    def setUp(self):
        Gate.objects.get_or_create(pk=1, defaults={"label": "test"})
        self.owner = seed_monsoon(date(2027, 6, 12), "synthetic")
        self.staff = User.objects.get(username="dispatcher")
        self.row = Request.objects.get(pk=41)
        self.start = self.row.desired
        self.ids = [1, 12, 26]

    def race(self, action):
        barrier = Barrier(2)

        def attempt(i):
            try:
                connections["default"].ensure_connection()
                barrier.wait(timeout=10)
                return action(i)
            except Problem as exc:
                return exc.data["code"]
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            return list(pool.map(attempt, range(2)))

    def post(self, path, data, token=None):
        from uuid import uuid4
        return self.client.post(path, data, content_type="application/json",
                                headers={"Idempotency-Key": str(token or uuid4())})

    def reserve(self, **changes):
        return self.post("/requests/41/reserve/", {
            "version": 2, "resources": self.ids, "start": self.start.isoformat(), **changes,
        })


def assign_slots():
    from datetime import timedelta
    from desk.models import Slot
    row = Request.objects.get(pk=41)
    for resource in [1, 12, 26]:
        Slot.objects.create(request=row, resource_id=resource, reason="booking",
                            start=row.desired, end=row.desired + timedelta(hours=4))
