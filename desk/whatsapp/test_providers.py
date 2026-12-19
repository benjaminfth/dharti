import base64
import io
import json
import os
from unittest import TestCase
from unittest.mock import Mock, patch

import httpx
from google import genai

from .gemini_service import GeminiAudioService
from .media import download_audio
from .test_agent import extraction


def response(body, status=200, mime="application/octet-stream"):
    result = Mock(status=status)
    result.read = io.BytesIO(body).read
    result.getheader.side_effect = lambda key, default: mime if key == "Content-Type" else default
    client = Mock()
    client.getresponse.return_value = result
    return client


@patch.dict(os.environ, WA_PHONE_ID="12", WA_GRAPH_VERSION="v23.0", WA_ACCESS_TOKEN="dummy",
            WHATSAPP_MAX_AUDIO_BYTES="32", GEMINI_MAX_INLINE_AUDIO_BYTES="24")
class MediaTests(TestCase):
    def download(self, data, *, host="lookaside.fbsbx.com", status=200):
        info = {"url": f"https://{host}/media/file?sig=example", "id": "123",
                "mime_type": "audio/ogg; codecs=opus"}
        first = response(json.dumps(info).encode())
        second = response(data, status)
        self.factory = Mock(side_effect=[first, second])
        result = download_audio("123", "12", connection=self.factory)
        self.assertEqual(first.request.call_args.args, ("GET", "/v23.0/123?phone_number_id=12"))
        self.assertEqual(second.request.call_args.kwargs["headers"]["Authorization"], "Bearer dummy")
        first.close.assert_called_once()
        second.close.assert_called_once()
        return result

    def test_ogg_codec_stripped(self):
        self.assertEqual(self.download(b"OggS"), (b"OggS", "audio/ogg"))

    def test_expired_empty_redirect_and_inline_overflow(self):
        for body, status in [(b"", 200), (b"gone", 404), (b"redirect", 302), (b"x" * 25, 200)]:
            with self.assertRaises(ValueError):
                self.download(body, status=status)

    def test_rejects_untrusted_media_host_before_sending_token(self):
        with self.assertRaises(ValueError):
            self.download(b"data", host="lookaside.fbsbx.com.invalid")
        self.assertEqual(self.factory.call_count, 1)


class GeminiWireTests(TestCase):
    @patch.dict(os.environ, GEMINI_API_KEY="fake", GEMINI_MODEL="test-model", GEMINI_MAX_RETRIES="1")
    def test_sdk_request_and_transient_retry(self):
        seen = []

        def handle(request):
            seen.append(json.loads(request.content))
            if len(seen) == 1:
                return httpx.Response(503, json={"error": {"message": "unavailable"}})
            return httpx.Response(200, json={"candidates": [
                {"content": {"role": "model", "parts": [{"text": extraction()}]}}
            ]})

        def factory(api_key, http_options):
            http_options.httpx_client = httpx.Client(transport=httpx.MockTransport(handle))
            return genai.Client(api_key=api_key, http_options=http_options, vertexai=False)

        service = GeminiAudioService(client_factory=factory, sleep=Mock())
        result = service.extract("checking_farmer", audio=(b"OggS-test", "audio/ogg"))
        self.assertEqual(result.intent, "booking")
        self.assertEqual(len(seen), 2)
        part = seen[-1]["contents"][0]["parts"][0]["inlineData"]
        self.assertEqual(base64.b64decode(part["data"]), b"OggS-test")
        self.assertEqual(part.get("mimeType", part.get("mime_type")), "audio/ogg")
        config = seen[-1]["generationConfig"]
        self.assertEqual(config["responseMimeType"], "application/json")
        self.assertIn("farmer", config["responseJsonSchema"]["properties"])
