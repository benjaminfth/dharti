import json
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from desk.models import (
    CompletionConfirmation,
    EquipmentType,
    Farmer,
    Notice,
    Plot,
    Request,
    Resource,
    Slot,
    Village,
)
from field.models import Job, Machine
from ledger.models import Charge


def _jpeg_upload(name="proof.jpg"):
    buf = BytesIO()
    Image.new("RGB", (16, 16), (40, 120, 60)).save(buf, format="JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class TwoStepCompletionTests(TestCase):
    def setUp(self):
        self.village = Village.objects.create(name="Sanwer", district="Indore", factor=1)
        self.owner = User.objects.create_user("owner1", password="pw")
        self.owner.groups.add(Group.objects.get_or_create(name="O")[0])
        self.dispatcher = User.objects.create_user("disp1", password="pw")
        self.dispatcher.groups.add(Group.objects.get_or_create(name="D")[0])
        self.operator = User.objects.create_user("op1", password="pw")
        self.operator.groups.add(Group.objects.get_or_create(name="F")[0])
        self.farmer_user = User.objects.create_user("farmer1", password="pw")
        self.farmer_user.groups.add(Group.objects.get_or_create(name="Farmer")[0])
        self.other_user = User.objects.create_user("farmer2", password="pw")
        self.other_user.groups.add(Group.objects.get_or_create(name="Farmer")[0])

        self.farmer = Farmer.objects.create(
            name="Ramesh", phone="+919826011001", village=self.village, user=self.farmer_user
        )
        self.other_farmer = Farmer.objects.create(
            name="Suresh", phone="+919826011002", village=self.village, user=self.other_user
        )
        self.plot = Plot.objects.create(
            farmer=self.farmer, village=self.village, label="East Field",
            original=Decimal("3"), unit="acre", factor=Decimal("1"), acres=Decimal("3"),
        )
        EquipmentType.objects.get_or_create(
            code="rotavator",
            defaults={
                "name": "Rotavator", "behavior": "rotavator", "position": 1,
                "requires_tractor": True, "requires_operator": True, "bookable": True,
                "rate": Decimal("1000.00"),
            },
        )
        self.tractor = Resource.objects.create(code="T55", kind="tractor")
        self.rotavator = Resource.objects.create(code="R55", kind="rotavator")
        self.op_res = Resource.objects.create(code="OP55", kind="operator", operator=self.operator)
        self.machine = Machine.objects.create(resource=self.tractor, meter=Decimal("100"))

        now = timezone.now()
        self.req = Request.objects.create(
            farmer=self.farmer, phone=self.farmer.phone, plot=self.plot, crop="wheat",
            channel="call", service="rotavator", desired=now - timedelta(hours=2),
            latest=now + timedelta(hours=4), duration=120, travel=30,
            rate=Decimal("1000.00"), state="running",
        )
        for res in (self.tractor, self.rotavator, self.op_res):
            Slot.objects.create(
                resource=res, request=self.req,
                start=now - timedelta(hours=2), end=now + timedelta(hours=2), reason="booking",
            )
        self.job = Job.objects.create(
            request=self.req, operator=self.operator, machine=self.machine,
            attachment=self.rotavator, start=now - timedelta(hours=1), initial=Decimal("100"),
        )

    def _submit(self):
        self.client.force_login(self.operator)
        return self.client.post(
            f"/jobs/{self.job.pk}/submit-completion/",
            {
                "final": "104", "idle": "0", "acres": "3", "assent": "true",
                "photo": _jpeg_upload(),
            },
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )

    def _confirm(self, user, conf_id, version=None, key=None):
        self.client.force_login(user)
        payload = {"version": version} if version is not None else {}
        return self.client.post(
            f"/completions/{conf_id}/confirm/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY=str(key or uuid4()),
        )

    @patch("desk.completions.send_whatsapp_notice", return_value=True)
    def test_two_step_submit_farmer_confirm_and_duplicate_block(self, mock_send):
        resp = self._submit()
        self.assertEqual(resp.status_code, 200)
        self.req.refresh_from_db()
        self.assertEqual(self.req.state, "pending_confirmation")
        conf = CompletionConfirmation.objects.get(request=self.req)
        self.assertEqual(conf.status, "pending_confirmation")
        self.assertEqual(conf.image_ref, f"db://field.job/{self.job.pk}/photo")
        self.assertFalse(Charge.objects.filter(request=self.req).exists())

        # Operator cannot confirm their own submission
        self.assertEqual(self._confirm(self.operator, conf.pk).status_code, 403)

        # Unrelated farmer cannot confirm or view proof
        self.assertEqual(self._confirm(self.other_user, conf.pk).status_code, 404)
        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(f"/completions/{conf.pk}/photo/").status_code, 404)

        # Owner sees pending confirmation on dashboard
        self.client.force_login(self.owner)
        self.assertContains(self.client.get("/completions/"), "Pending Farmer Confirmation")

        # Farmer sees pending confirmation + Confirm Completion button + photo
        self.client.force_login(self.farmer_user)
        self.assertContains(self.client.get("/farmer/jobs/"), "Confirm Completion")
        photo = self.client.get(f"/completions/{conf.pk}/photo/")
        self.assertEqual(photo.status_code, 200)
        self.assertEqual(photo["Content-Type"], "image/jpeg")

        # Farmer confirms -> Completed, bill created, WhatsApp notice enqueued once
        with self.captureOnCommitCallbacks(execute=True):
            c_resp = self._confirm(self.farmer_user, conf.pk, version=conf.version)
        self.assertEqual(c_resp.status_code, 200)
        self.req.refresh_from_db()
        conf.refresh_from_db()
        self.assertEqual(self.req.state, "done")
        self.assertEqual(conf.status, "confirmed")
        self.assertEqual(conf.confirmed_role, "Farmer")
        self.assertEqual(conf.confirmed_by_id, self.farmer_user.pk)
        self.assertIsNotNone(conf.confirmed_at)
        self.assertTrue(Charge.objects.filter(request=self.req).exists())
        self.assertEqual(Notice.objects.filter(key=f"completion:{self.req.pk}").count(), 1)
        mock_send.assert_called_once()

        # Duplicate confirmation blocked
        dup = self._confirm(self.owner, conf.pk)
        self.assertEqual(dup.status_code, 409)

        # Farmer completion history displays confirmed work
        self.client.force_login(self.farmer_user)
        history = self.client.get("/farmer/jobs/")
        self.assertContains(history, "Completion history")
        self.assertContains(history, "Farmer")

    @patch("desk.completions.send_whatsapp_notice", return_value=False)
    def test_dispatcher_confirm_and_retry_failed_whatsapp_keeps_completed(self, mock_send):
        self._submit()
        conf = CompletionConfirmation.objects.get(request=self.req)
        with self.captureOnCommitCallbacks(execute=True):
            res = self._confirm(self.dispatcher, conf.pk, version=conf.version)
        self.assertEqual(res.status_code, 200)
        conf.refresh_from_db()
        self.req.refresh_from_db()
        self.assertEqual(self.req.state, "done")
        self.assertEqual(conf.confirmed_role, "Dispatcher")

        # Mark notice failed and verify retry endpoint keeps request Completed
        conf.notice.state = "failed"
        conf.notice.save(update_fields=["state"])
        self.client.force_login(self.owner)
        retry = self.client.post(f"/completions/{conf.pk}/retry-notice/")
        self.assertEqual(retry.status_code, 200)
        self.req.refresh_from_db()
        self.assertEqual(self.req.state, "done")
