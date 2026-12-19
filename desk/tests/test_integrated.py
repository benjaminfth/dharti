import time
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4
import wave

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from desk.inbox import record_events
from desk.models import Notice, WhatsAppEvent
from field.models import Fill, Job
from ledger.models import Charge
from .dispatch import DispatchCase


class WorkflowTests(DispatchCase):
    def test_signed_work(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.reserve().status_code, 200)
        self.client.force_login(User.objects.get(username="operator01"))
        with patch("field.services.now", return_value=self.start):
            job = self.post("/requests/41/start/", {"version": 3, "initial": "100"}).json()["id"]
        self.assertContains(self.client.get("/work/"), "Diesel refills")
        self.assertEqual(self.post(f"/jobs/{job}/fuel/", {"litres":"3", "cost":"240.00"}).status_code, 200)
        self.assertEqual(Fill.objects.get().machine, Job.objects.get().machine)
        data = {"final":"104", "idle":"1", "acres":"2"}
        quote = self.post(f"/jobs/{job}/quote/", data).json()
        raw = BytesIO()
        Image.new("RGB", (8, 8)).save(raw, "PNG")
        key = str(uuid4())
        for _ in range(2):
            with patch("field.services.now", return_value=self.start + timedelta(hours=4)):
                response = self.client.post(f"/jobs/{job}/finish/", {
                    **data, "assent":"true", "photo":SimpleUploadedFile("field.png", raw.getvalue())},
                    headers={"Idempotency-Key":key})
            self.assertEqual(response.status_code, 200)
        self.assertEqual(str(Charge.objects.get().amount), quote["amount"])
        self.assertContains(self.client.get("/bills/"), "3000.00")
        self.assertEqual(self.client.get(f"/jobs/{job}/proof/").status_code, 200)
        self.client.force_login(User.objects.get(username="operator02"))
        self.assertNotContains(self.client.get("/bills/"), "3000.00")
        self.assertEqual(self.client.get(f"/jobs/{job}/proof/").status_code, 404)


@patch.dict("os.environ", WA_PHONE_ID="12", WA_GRAPH_VERSION="v23.0",
            WA_ACCESS_TOKEN="fake", WA_ALLOWED_PHONES="+12025550123")
class ChannelWorkflow(DispatchCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.staff)
        self.row.phone = self.row.farmer.phone = "+12025550123"
        self.row.save()
        self.row.farmer.save()
        record_events("12", [("wamid.in", "incoming", {
            "from":"12025550123", "timestamp":str(int(time.time())), "type":"text", "body":"Hello"})])

    @patch("desk.messaging.cloud.submit", return_value=("accepted", "wamid.out=="))
    def test_approval(self, send):
        self.assertEqual(self.reserve().status_code, 200)
        self.reserve()
        send.assert_called_once()
        self.assertEqual(send.call_args.args[0]["phone"], "12025550123")
        record_events("12", [("wamid.out==", "status.read", {}), ("wamid.out==", "status.sent", {})])
        self.assertEqual(Notice.objects.get().state, "read")
        self.assertEqual(self.client.get("/api/messages/").json()["items"][0]["request"], 41)

    @patch("desk.messaging.cloud.submit", return_value=("failed", None))
    def test_rejection(self, send):
        token = uuid4()
        for _ in range(2):
            self.post("/requests/41/cancel/", {"version":2, "reason":"rain"}, token)
        send.assert_called_once()
        self.assertIn("#41", send.call_args.args[0]["body"])
        self.assertEqual(Notice.objects.get().state, "failed")

    @patch("desk.messaging.cloud.submit", side_effect=[("accepted","wamid.text"),("accepted","wamid.voice")])
    @patch("httpx.post")
    def test_replies(self, upload, send):
        upload.return_value.raise_for_status.return_value.json.return_value = {"id":"99"}
        self.assertContains(self.client.get("/inbox/"), "Hello")
        url = f"/inbox/{WhatsAppEvent.objects.get().pk}/reply/"
        token = str(uuid4())
        for _ in range(2):
            self.assertEqual(self.client.post(url, {"token":token,"body":"Hi"}).status_code,302)
        buf = BytesIO()
        with wave.open(buf,"wb") as wav:
            wav.setparams((1,2,8000,0,"NONE",""))
            wav.writeframes(bytes(16000))
        self.client.post(url, {"token":str(uuid4()), "voice":SimpleUploadedFile("a.wav",buf.getvalue())})
        self.assertEqual(send.call_count, 2)
        self.assertEqual(send.call_args.args[0]["reply_to"], "wamid.in")
        self.assertEqual(send.call_args.args[0]["media_id"], "99")
        self.assertTrue(upload.call_args.kwargs["files"]["file"][1].startswith(b"OggS"))

    @patch("desk.chat.download_audio", return_value=(b"OggS", "audio/ogg"))
    def test_incoming_voice(self, download):
        record_events("12", [("voice", "incoming", {
            "from":"12025550123", "timestamp":str(int(time.time())), "type":"audio", "id":"123"})])
        event = WhatsAppEvent.objects.get(message_id="voice")
        url = f"/inbox/{event.pk}/audio/"
        self.assertEqual(self.client.get(url).content, b"OggS")
        self.client.force_login(User.objects.get(username="operator01"))
        self.assertEqual(self.client.get(url).status_code, 403)
        download.assert_called_once_with("123", "12")

    @patch("desk.messaging.cloud.submit")
    def test_stop_blocks_delivery_after_another_message(self, submit):
        for text in ["STOP", "hello"]:
            record_events("12", [(text, "incoming", {"from":"12025550123", "body":text,
                "timestamp":str(int(time.time())), "type":"text"})])
        self.reserve()
        submit.assert_not_called()
