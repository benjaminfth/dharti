from datetime import timedelta
from uuid import uuid4

from django.contrib.auth.models import User
from django.utils import timezone

from field.models import Job, Machine
from shared.commands import execute
from shared.errors import Problem
from desk import booking
from desk.models import Event, Notice, Request, Resource, Slot
from desk.notices import claim_notice
from desk.queries import dashboard_context
from .dispatch import DispatchCase


class RecoveryTests(DispatchCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.staff)
        self.combine = Resource.objects.get(code="C01")
        self.machine = Machine.objects.create(resource=self.combine, meter=100)
        self.operator = User.objects.get(username="operator01")
        self.when = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)

    def assignment(self, offset, state="reserved"):
        start = self.when + timedelta(hours=offset)
        row = Request.objects.create(
            farmer=self.row.farmer, plot=self.row.plot, crop=self.row.crop, phone=self.row.phone,
            channel="call", service="combine", desired=start, latest=start + timedelta(hours=4),
            duration=120, travel=30, state=state, rate="2000.00", version=3,
        )
        for unit in (self.combine.pk, 26):
            Slot.objects.create(request=row, reason="booking", resource_id=unit,
                                start=start - timedelta(minutes=30), end=start + timedelta(hours=2))
        return row

    def command(self, row, apply, token=None):
        # Exercise the internal callback boundary without adding B's HTTP endpoints.
        return execute(actor_id=self.staff.pk, roles="DO", token=token or uuid4(),
                       action="test_recovery", subject=f"request:{row.pk}", payload={},
                       scope=lambda _: Request.objects.get(pk=row.pk), apply=apply)

    def test_three_waiting_and_interrupted(self):
        current = self.assignment(-52, "running")
        job = Job.objects.create(request=current, machine=self.machine, operator=self.operator,
                                 start=current.desired, initial=100, final=101, idle=1,
                                 end=current.desired + timedelta(hours=1), state="interrupted")
        expired = self.assignment(-60)
        waiting = [self.assignment(i) for i in (0, 4, 8)]
        rows = [current, *waiting]
        ids = [r.pk for r in rows]
        old = Notice.objects.create(request=waiting[0], recipient=current.phone, body="old",
                                    key=f"booking:{waiting[0].pk}:3:confirmation", kind="confirmation")
        self.machine.down = True
        self.machine.save()
        def recover(actor, row):
            self.assertEqual(booking.disrupt(self.combine), ids)
            self.assertEqual(booking.disrupt(self.combine), [])
            return row.pk, "recovered"

        token = uuid4()
        ack = self.command(current, recover, token)
        self.assertEqual(self.command(current, recover, token), ack)
        self.assertEqual(Event.objects.count(), 1)
        old.refresh_from_db()
        self.assertEqual(old.state, "suppressed")
        self.assertEqual(Slot.objects.filter(request_id__in=ids, released__isnull=False).count(), 8)
        self.assertEqual(Slot.objects.filter(request=expired, released=None).count(), 2)
        self.assertEqual(Slot.objects.filter(reason="leave", released=None).count(), 2)
        self.assertEqual(Notice.objects.filter(state="pending", kind="change").count(), 4)
        for r in rows:
            before = r.created_at
            r.refresh_from_db()
            self.assertEqual((r.created_at, r.state, r.version), (before, "queued", 4))
        job.refresh_from_db()
        self.assertEqual((job.initial, job.final, job.idle, job.state), (100, 101, 1, "interrupted"))
        board = dashboard_context(timezone.localdate(self.when))
        self.assertEqual([r["id"] for r in board["attention"]], ids)
        notice = Notice.objects.get(request=current)
        self.assertIn("मशीन खराब", claim_notice(self.staff, uuid4(), notice.pk)["body"])
        row = waiting[0]
        path = f"/requests/{row.pk}/reserve/"
        data = {"version": 4, "start": row.desired.isoformat(), "resources": [self.combine.pk, 26]}
        self.assertEqual(self.post(path, data).json()["code"], "slot_taken")
        clash = Slot.objects.create(resource=Resource.objects.get(code="C02"), reason="leave",
                                    start=row.desired, end=row.latest)
        self.assertEqual(self.post(path, {**data, "resources": [clash.resource_id, 26]}).status_code, 409)
        clash.released = timezone.now()
        clash.save()
        other = Resource.objects.get(code="C02")
        data["resources"] = [other.pk, 26]
        self.assertEqual(self.post(path, data).status_code, 200)
        self.assertEqual(Notice.objects.get(request=row, key=f"booking:{row.pk}:4:change").state,
                         "suppressed")
        self.assertEqual(Notice.objects.get(request=row, state="pending").kind, "change")

    def test_unclosed_visit_aborts_whole_recovery(self):
        first = self.assignment(0)
        running = self.assignment(-48, "running")
        Job.objects.create(request=running, machine=self.machine, operator=self.operator,
                           start=running.desired, initial=100)
        with self.assertRaises(Problem):
            self.command(first, lambda actor, row: booking.disrupt(self.combine))
        first.refresh_from_db()
        self.assertEqual(first.state, "reserved")
        self.assertFalse(Slot.objects.filter(released__isnull=False).exists())
        self.assertFalse(Notice.objects.exists())
        self.assertFalse(Event.objects.exists())

    def test_completion_rollback_replay_and_pricing(self):
        parent = self.assignment(-48, "running")
        def failed(actor, row):
            booking.complete(row)
            self.assertTrue(Request.objects.filter(parent=row).exists())
            raise Problem(503, "unavailable", "Posting unavailable.")

        with self.assertRaises(Problem):
            self.command(parent, failed)
        self.assertFalse(Request.objects.filter(parent=parent).exists())
        self.assertEqual(Slot.objects.filter(request=parent, released=None).count(), 2)

        def finish(actor, row):
            booking.complete(row)
            return row.pk, "done"

        token = uuid4()
        a, b = self.race(lambda _: self.command(parent, finish, token))
        self.assertEqual(a, b)
        self.assertEqual(Event.objects.count(), 1)
        child = Request.objects.get(parent=parent)
        self.assertEqual((child.farmer, child.plot, child.crop, child.phone),
                         (parent.farmer, parent.plot, parent.crop, parent.phone))
        self.assertEqual((child.service, child.state, child.rate), ("reaper", "queued", None))
        day = timezone.localdate(child.desired)
        self.assertEqual(day, timezone.localdate() + timedelta(days=1))
        self.assertEqual(child.latest - child.desired, timedelta(days=7))
        self.assertEqual(dashboard_context(day)["labels"][child.pk]["followup"]["status"], "Awaiting rate")
        reaper = Resource.objects.get(code="RP01")
        data = {"version": 1, "resources": [reaper.pk, 26], "start": child.desired.isoformat()}
        path = f"/requests/{child.pk}/"
        self.assertEqual(self.post(path + "reserve/", data).status_code, 422)
        terms = {"version": 1, "service": "reaper", "farmer": child.farmer_id, "plot": child.plot_id,
                 "crop": child.crop, "duration": 100, "travel": 30, "rate": "750.00",
                 "desired": child.desired.isoformat(), "latest": child.latest.isoformat()}
        self.assertEqual(self.post(path+"queue/", {**terms, "plot": 2}).status_code, 400)
        self.assertEqual(self.post(path+"queue/", terms).status_code, 200)
        self.assertEqual(dashboard_context(day)["labels"][child.pk]["followup"]["status"], "Awaiting slot")
        self.assertEqual(self.command(parent, finish, token), a)
        # A second delivery with a fresh outer token must also preserve agreed terms.
        def redeliver(actor, row):
            return booking.enqueue_reaper(row), "already_queued"
        self.assertEqual(self.command(parent, redeliver)["id"], child.pk)
        self.assertEqual(Request.objects.get(parent=parent).rate, 750)
        self.assertEqual(self.post(path+"reserve/", {**data, "version": 2}).status_code, 200)
        self.assertFalse(dashboard_context(day)["attention"])

    def test_stale_fault_revision_cannot_be_claimed(self):
        row = self.assignment(0)

        def recover(actor, target):
            booking.disrupt(self.combine)
            return target.pk, "queued"

        self.command(row, recover)
        notice = Notice.objects.get(request=row, kind="change")
        # Simulate a later revision with the notice still pending.
        Request.objects.filter(pk=row.pk).update(version=row.version + 2)
        result = claim_notice(self.staff, uuid4(), notice.pk)
        self.assertEqual(result["status"], "suppressed")
        self.assertNotIn("recipient", result)
        self.assertNotIn("body", result)

    def test_cancel_suppresses_disruption_and_preserves_history(self):
        row = self.assignment(0)
        def recover(actor, target):
            booking.disrupt(self.combine)
            return target.pk, "queued"
        self.command(row, recover)
        old = Notice.objects.get(request=row)
        result = self.post(f"/requests/{row.pk}/cancel/", {"version": 4, "reason": "no restart"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(Notice.objects.get(request=row, state="pending").kind, "cancel")
        with self.assertRaises(Problem):
            claim_notice(self.staff, uuid4(), old.pk)
        self.assertEqual(Slot.objects.filter(request=row, released__isnull=False).count(), 2)

    def test_other_service_has_no_child(self):
        self.row.state = "running"
        self.row.save()
        def finish(actor, row):
            booking.complete(row)
            return row.pk, "done"
        self.command(self.row, finish)
        self.assertFalse(Request.objects.filter(parent=self.row).exists())
