import hmac
import json
from unittest.mock import Mock, patch

from django.test import TestCase

from desk.models import WhatsAppEvent
from .cloud import submit


@patch.dict("os.environ", WA_PHONE_ID="12", WA_APP_SECRET="secret",
            WA_VERIFY_TOKEN="verify", WA_ACCESS_TOKEN="fake", WA_GRAPH_VERSION="v23.0")
class ChannelTests(TestCase):
    url = "/whatsapp/webhook/"

    def test_verify(self):
        params = {"hub.mode": "subscribe", "hub.challenge": "123", "hub.verify_token": "verify"}
        self.assertEqual(self.client.get(self.url, params).content, b"123")
        params["hub.verify_token"] = "wrong"
        self.assertEqual(self.client.get(self.url, params).status_code, 403)

    def test_replay(self):
        value = {"metadata": {"phone_number_id": "12"},
                 "messages": [{"type": kind, "id": kind, "from": "123", "timestamp": "1",
                               kind: {"body": "hello", "id": "42"}}
                              for kind in ("text", "audio", "document", "image")],
                 "statuses": [{"id": "out", "status": s} for s in ("read", "sent")]}
        body = json.dumps({"object": "whatsapp_business_account", "entry": [
            {"changes": [{"field": "messages", "value": value}]}]}).encode()
        signature = "sha256=" + hmac.digest(b"secret", body, "sha256").hex()
        self.assertEqual(self.client.post(self.url, body, "application/json").status_code, 403)
        for _ in range(2):
            result = self.client.post(self.url, body, "application/json",
                                      HTTP_X_HUB_SIGNATURE_256=signature)
            self.assertEqual(result.status_code, 200)
        self.assertEqual(WhatsAppEvent.objects.count(), 6)
        self.assertEqual(WhatsAppEvent.objects.get(message_id="audio").payload["id"], "42")

    def test_dispatch(self):
        claim = dict(phone="15555550123", authorized=True, verified=True, consent=True,
                     opted_out=False, type="text", body="hello", in_window=True)
        factory = Mock()
        for key in ("authorized", "verified", "consent", "opted_out", "in_window"):
            self.assertEqual(submit({**claim, key: not claim[key]}, connection=factory)[0], "blocked")
        factory.assert_not_called()
        client = factory.return_value
        response = client.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"messages":[{"id":"abc"}]}'
        self.assertEqual(submit(claim, connection=factory), ("accepted", "abc"))
        self.assertEqual(json.loads(client.request.call_args.args[2])["text"]["body"], "hello")
        response.status = 429
        self.assertEqual(submit(claim, connection=factory)[0], "rate_limited")
        client.request.side_effect = TimeoutError
        self.assertEqual(submit(claim, connection=factory)[0], "uncertain")
        self.assertEqual(client.request.call_count, 3)

    @patch.dict("os.environ", WHATSAPP_CONVERSATION_STORE="desk.whatsapp.test_agent.FakeStore",
                WHATSAPP_BUSINESS_ADAPTER="desk.whatsapp.test_agent.FakeBusiness")
    def test_signed_callback_to_worker_contract(self):
        from .processor import process_event
        from .schemas import GeminiExtraction
        from .test_agent import FakeBusiness, FakeStore, PHONE, event, extraction

        store, service = FakeStore(), FakeBusiness()
        service.farmer_id = "F1"
        item = event(text="I want to book a seed drill")
        value = {"metadata": {"phone_number_id": item.account},
                 "messages": [{"id": item.message_id, "from": PHONE[1:], "type": "text",
                               "timestamp": item.payload["timestamp"],
                               "text": {"body": item.payload["body"]}}]}
        body = json.dumps({"object": "whatsapp_business_account", "entry": [
            {"changes": [{"field": "messages", "value": value}]}]}).encode()
        signature = "sha256=" + hmac.digest(b"secret", body, "sha256").hex()
        response = self.client.post(self.url, body, "application/json",
                                    HTTP_X_HUB_SIGNATURE_256=signature)
        self.assertEqual(response.status_code, 200)
        saved = WhatsAppEvent.objects.get(kind="incoming")
        with (
            patch("desk.whatsapp.test_agent.FakeStore", return_value=store),
            patch("desk.whatsapp.test_agent.FakeBusiness", return_value=service),
            patch("desk.whatsapp.processor.GeminiAudioService.extract") as extract,
        ):
            extract.return_value = GeminiExtraction.model_validate_json(
                extraction(request={"equipment_type": "seed_drill"}))
            self.assertEqual(process_event(saved), "done")
            self.assertEqual(process_event(saved), "duplicate")
            extract.assert_called_once_with("checking_farmer", text=item.payload["body"], audio=None)
        self.assertEqual(service.lookup, [PHONE])
        self.assertIn("date", store.results[0].reply)
        self.assertFalse(service.bookings)
