import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.test import RequestFactory, SimpleTestCase, override_settings
from whitenoise.middleware import WhiteNoiseMiddleware


class LaunchTests(SimpleTestCase):
    def test_collected_launch_assets(self):
        with TemporaryDirectory() as directory, override_settings(
            STATIC_ROOT=Path(directory), WHITENOISE_USE_FINDERS=False, WHITENOISE_AUTOREFRESH=False
        ):
            call_command("collectstatic", interactive=False, verbosity=0)
            static = WhiteNoiseMiddleware(lambda request: self.fail(request.path))
            def asset(name, mime):
                path = "/static/mobile/v1/" + name
                response = static(RequestFactory().get(path))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"].split(";")[0], mime)
                try:
                    return b"".join(response.streaming_content)
                finally:
                    response.close()

            manifest = json.loads(asset("work.webmanifest", "application/manifest+json"))
            self.assertEqual(manifest["name"], "Dharti Work")
            self.assertEqual(manifest["start_url"], "/work/")
            self.assertEqual(manifest["scope"], "/")
            self.assertEqual(manifest["display"], "standalone")
            self.assertEqual([icon["sizes"] for icon in manifest["icons"]], ["192x192", "512x512"])
            for icon in manifest["icons"]:
                png = asset(icon["src"], "image/png")
                self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">II", png[16:24]), tuple(map(int, icon["sizes"].split("x"))))
            self.assertIsNone(finders.find("mobile/release/c01/work.html"))
