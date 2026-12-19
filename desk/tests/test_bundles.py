from datetime import timedelta
from uuid import uuid4

from desk.bundles import validate
from desk.models import Slot, Request, Resource
from field.models import Machine
from shared.commands import execute
from shared.errors import Problem
from .dispatch import DispatchCase


class BundleTests(DispatchCase):
    def test_shared_tractor(self):
        other = Request.objects.get(pk=41)
        other.pk = None
        other.save()
        def attempt(i):
            row = [self.row, other][i]
            ids = [[1, 12, 26], [1, 11, 27]][i]

            def apply(actor, target):
                left, right = validate(target, self.start, ids)
                for pk in ids:
                    Slot.objects.create(resource_id=pk, start=left, end=right,
                                        reason="booking", request=target)
                return target.pk, "reserved"

            return execute(actor_id=self.staff.pk, token=uuid4(), roles="DO", action="race",
                           subject=f"request:{row.pk}", payload=ids, scope=lambda _: row,
                           apply=apply)["status"]

        self.assertCountEqual(self.race(attempt), ["reserved", "slot_taken"])
        self.assertEqual(Slot.objects.filter(reason="booking").count(), 3)

    def test_exact_leave_travel_and_active(self):
        for ids in ([1, 12, 34], [1, 12], [1, 12, 12], [1, 13, 26]):
            with self.assertRaises(Problem):
                validate(self.row, self.start, ids)
        left, right = validate(self.row, self.start, self.ids)
        self.assertEqual(left, self.start - timedelta(minutes=30))
        slot = Slot.objects.create(start=right, end=right + timedelta(hours=1),
                                   reason="leave", resource_id=1)
        validate(self.row, self.start, self.ids)
        slot.start = right - timedelta(seconds=1)
        slot.save()
        with self.assertRaises(Problem):
            validate(self.row, self.start, self.ids)
        slot.released = self.start
        slot.save()
        Machine.objects.create(resource_id=1, down=True)
        with self.assertRaises(Problem):
            validate(self.row, self.start, self.ids)
        tool = Request.objects.get(pk=42)
        with self.assertRaises(Problem):
            validate(tool, self.start, [Resource.objects.get(code="PMP01").pk])
