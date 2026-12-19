"""Opt-in browser test against Django's disposable live test server."""
import os
from pathlib import Path
import secrets
import subprocess
from unittest import skipUnless
from unittest.mock import patch

from django.core.management import call_command
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings


@skipUnless(os.environ.get("C02_BROWSER") == "1", "Requires Playwright Core and Chrome")
@override_settings(SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False)
class OperatorBrowserTest(StaticLiveServerTestCase):
    host = "127.0.0.1"

    def test_operator_session(self):
        password = secrets.token_urlsafe(24)
        root = Path(__file__).resolve().parents[2]
        with patch.dict(os.environ, DEMO_PASSWORD=password, DHARTI_ENV="demo", DEMO_MODE="true"):
            call_command("seed_demo", scenario="monsoon")
        env = {key: os.environ[key] for key in (
            "PATH", "NODE_PATH", "CHROME_PATH", "C02_SCREENSHOT", "SystemRoot",
            "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "HOME",
        ) if key in os.environ}
        env["DEMO_PASSWORD"] = password
        for ticket in ("c10", "c02", "c03", "c04", "c06"):
            with self.subTest(ticket=ticket):
                subprocess.run(
                    ["node", str(root / f"mobile/tests/{ticket}.cjs"), self.live_server_url],
                    env=env, check=True, timeout=90,
                )
        if os.environ.get("C08_BROWSER") == "1":
            from desk.whatsapp.test_messages import verify_messages
            verify_messages(root, env, self.live_server_url)
