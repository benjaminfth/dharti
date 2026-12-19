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
