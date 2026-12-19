"""Twilio Sandbox transport for desk booking notices. Never handles agent replies."""
import logging
import os
import re
from dataclasses import dataclass

from twilio.base.exceptions import TwilioRestException
from twilio.http.http_client import TwilioHttpClient
from twilio.rest import Client

from shared.errors import Problem
from .phone import normalize_phone

SID = re.compile(r"SM[0-9a-fA-F]{32}")
STATES = {
    "accepted": "queued", "scheduled": "queued", "queued": "queued", "sending": "queued",
    "sent": "sent", "delivered": "delivered", "read": "read",
    "failed": "failed", "undelivered": "failed", "canceled": "failed",
}


@dataclass(frozen=True)
class Dispatch:
    """Only returned by A07 after a fresh claim has committed."""
    notice_id: int
    recipient: str
    body: str
    verified: bool
    joined: bool
    consent: bool
    opted_out: bool
    current: bool
    in_window: bool


def unavailable():
    return Problem(500, "provider_unavailable", "WhatsApp sandbox is unavailable. Contact dispatch.")


class Sandbox:
    def __init__(self):
        account = os.getenv("TWILIO_ACCOUNT_SID", "")
        token = os.getenv("TWILIO_AUTH_TOKEN", "")
        if not re.fullmatch(r"AC[0-9a-fA-F]{32}", account) or not token.strip():
            raise unavailable()
        try:
            self.allowed = normalize_phone(os.environ["DEMO_PHONE"])
            sender = os.environ["TWILIO_WHATSAPP_FROM"].removeprefix("whatsapp:")
            self.sender = "whatsapp:" + normalize_phone(sender)
        except (KeyError, ValueError):
            raise unavailable() from None
        # The SDK's request logger can include provider URLs and identifiers.
        quiet = logging.Logger("sandbox", level=logging.CRITICAL + 1)
        http = TwilioHttpClient(timeout=10, max_retries=0, logger=quiet)
        self.client = Client(account, token, http_client=http)

    def send(self, notice_id, claim):
        try:
            phone = normalize_phone(claim.recipient)
        except ValueError:
            return "suppressed", None
        if (claim.notice_id != notice_id or phone != self.allowed or claim.opted_out is not False
                or not all(flag is True for flag in (
                    claim.verified, claim.joined, claim.consent, claim.current, claim.in_window))
                or not isinstance(claim.body, str) or not 0 < len(claim.body.strip()) <= 1600):
            return "suppressed", None
        try:
            message = self.client.messages.create(
                from_=self.sender, to="whatsapp:" + phone, body=claim.body,
            )
            if not SID.fullmatch(message.sid or ""):
                return "uncertain", None
            return STATES.get(message.status, "uncertain"), message.sid
        except TwilioRestException as exc:
            if isinstance(exc.status, int) and 400 <= exc.status < 500 and exc.status != 408:
                return "failed", None
        except Exception:
            # A transport failure does not establish whether Twilio accepted the POST.
            pass
        return "uncertain", None

    def fetch(self, sid):
        try:
            message = self.client.messages(sid).fetch()
            if message.sid == sid and message.status in STATES:
                return STATES[message.status]
        except Exception:
            pass
        raise unavailable()
