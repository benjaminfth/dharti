from uuid import uuid4

from django.db import transaction

from desk.models import Notice, Event
from desk.notices import claim_notice, enqueue, read_notice, record_result
from shared.commands import lock_gate
from shared.errors import Problem
from .dispatch import DispatchCase


class NoticeTests(DispatchCase):
    def prepare(self):
        with transaction.atomic():
            lock_gate()
            self.row.state = "reserved"
            self.row.save()
            notice = enqueue(self.row, "confirmation", self.start)
            self.assertEqual(notice, enqueue(self.row, "confirmation", self.start))
            return notice.pk

    def test_one_dispatch_and_result(self):
        pk = self.prepare()
        self.assertNotEqual(read_notice(self.staff, pk)["recipient"], self.row.phone)
        token = uuid4()
        results = self.race(lambda _: claim_notice(self.staff, token, pk))
        self.assertEqual(sum("recipient" in r for r in results), 1)
        self.assertEqual(Event.objects.count(), 1)
        self.assertNotIn("recipient", Event.objects.get().result)
        with self.assertRaises(Problem):
            claim_notice(self.owner, uuid4(), pk)
        record_result(self.staff, uuid4(), pk, "queued", "SM123")
        with self.assertRaises(Problem):
            record_result(self.owner, uuid4(), pk, "sent", "SM999")
        record_result(self.owner, uuid4(), pk, "delivered", "SM123")
        self.assertEqual(read_notice(self.owner, pk)["state"], "delivered")

    def test_rollback_and_suppression(self):
        with self.assertRaises(RuntimeError), transaction.atomic():
            self.prepare()
            raise RuntimeError
        self.assertFalse(Notice.objects.exists())
        for state in ("cancelled", "reserved"):
            pk = self.prepare()
            self.row.state = state
            self.row.version += 1
            self.row.save()
            result = claim_notice(self.owner, uuid4(), pk)
            self.assertEqual(result["status"], "suppressed")
            self.assertNotIn("recipient", result)
