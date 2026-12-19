from datetime import timedelta

from desk.models import Notice, Request, Slot
from .dispatch import DispatchCase


class MoveTests(DispatchCase):
    def test_preserve_old_slots_and_replace(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.reserve().status_code, 200)
        slots = Slot.objects.filter(request=self.row, released=None)
        old = set(slots.values_list("pk", flat=True))
        self.assertEqual(self.reserve(version=3, resources=[2, 11, 34]).status_code, 409)
        self.assertEqual(set(slots.values_list("pk", flat=True)), old)
        self.assertEqual(self.reserve(version=3, resources=[2, 11, 26]).status_code, 200)
        self.assertEqual(slots.count(), 3)
        self.assertFalse(slots.filter(pk__in=old).exists())
        self.assertEqual(Notice.objects.get(kind="confirmation").state, "suppressed")
        self.assertEqual(Notice.objects.get(kind="change").state, "pending")
        response = self.post("/requests/41/cancel/", {"version": 4, "reason": "rain"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(slots.exists())
        self.assertEqual(Notice.objects.get(state="pending").kind, "cancel")

    def test_older_feasible_first(self):
        self.client.force_login(self.staff)
        later = Request.objects.get(pk=41)
        later.pk = None
        later.duration = 90
        later.save()
        data = {"version": 2, "resources": self.ids, "start": self.start.isoformat()}
        path = f"/requests/{later.pk}/reserve/"
        self.assertEqual(self.post(path, data).json()["code"], "queue_blocked")
        Slot.objects.create(start=self.start + timedelta(hours=2), end=self.row.latest,
                            resource_id=26, reason="leave")
        self.assertEqual(self.post(path, data).status_code, 200)
