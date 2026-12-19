import json
import os
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase

from shared.errors import Problem
from . import notices, screens
from .delivery import Dispatch
from .readiness import notice_example
from .test_delivery import actor, ENV, PHONE, SID


class MessagesTests(SimpleTestCase):
    def test_role_and_filters(self):
        for view in (screens.read_messages, screens.messages):
            for role, query, expected in (("M", "", 403), ("F", "", 403), ("O", "?page=0", 400),
                                          ("D", "?kind=x&kind=y", 400), ("D", "?to=123", 400)):
                request = RequestFactory().get("/" + query)
                request.user = actor(role)
                with self.assertRaises(Problem) as error:
                    view(request)
                self.assertEqual(error.exception.status, expected)

    @patch.object(screens, "services")
    def test_scoped_and_masked(self, services):
        request = RequestFactory().get("/?page=2&kind=booking&sort=-id")
        request.user = actor("O")
        row = dict(notice_example(), sid=SID, recipient_hint=PHONE, recipient=PHONE)
        services.return_value.list_notices.return_value = dict(items=[row], has_more=False)
        payload = json.loads(screens.read_messages(request).content)
        services.return_value.list_notices.assert_called_once_with(request.user, page=2, kind="booking", sort="-id")
        self.assertEqual(payload, dict(page=2, has_more=False, items=[dict(notice_example(), recipient_hint="***")]))

    @patch.object(notices, "import_module", side_effect=ModuleNotFoundError(name="desk.notices"))
    def test_missing_service(self, module):
        with self.assertRaises(Problem) as error:
            notices.services()
        self.assertEqual(error.exception.data["code"], "notices_unavailable")


def verify_messages(root, env, url):
    """Share the mobile suite's disposable login fixture. No real desk writes or SDK calls."""
    row = notice_example()

    def record(user, token, pk, state, sid):
        row.update(state=state, sid=sid)
        return dict(id=pk, status=state, event=1)

    with (patch.dict(os.environ, ENV), patch.object(notices, "services") as services,
          patch.object(screens, "services", services), patch("desk.whatsapp.delivery.Client") as client):
        desk = services.return_value
        desk.list_notices.return_value = dict(items=[row, dict(row, id=9, request=42, state="uncertain",
                                                              body="बुकिंग का संदर्भ 42।")], has_more=False)
        desk.claim_notice.return_value = Dispatch(8, PHONE, row["body"], True, True, True, False, True, True)
        desk.read_notice.return_value = row
        desk.record_result.side_effect = record
        messages = client.return_value.messages
        messages.create.return_value = SimpleNamespace(sid=SID, status="queued")
        messages.return_value.fetch.return_value = SimpleNamespace(sid=SID, status="delivered")
        subprocess.run(["node", str(root / "desk/whatsapp/c08.cjs"), url],
                       env=env, check=True, timeout=60)
        messages.create.assert_called_once()
        messages.assert_called_once_with(SID)
        messages.return_value.fetch.assert_called_once()
