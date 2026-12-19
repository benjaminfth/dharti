"""Entry point for the backend worker after the signed inbox transaction commits."""
import os
import re
from datetime import datetime

from django.utils.module_loading import import_string

from .adapters import get_business_adapter
from .contracts import Claim, ConversationStore, Decision, Incoming
from .conversation import advance, command, handoff
from .gemini_service import GeminiAudioService
from .media import download_audio
from .phone import normalize_phone
from .schemas import IST


class TransitionFailed(Exception):
    """Must escape store.finish so that all local service writes roll back."""


def read_event(event):
    """Consume the existing WhatsAppEvent shape, never an HTTP or model-supplied DTO."""
    if event.kind != "incoming":
        return None
    account = os.environ["WA_PHONE_ID"]
    if not re.fullmatch("[0-9]{1,32}", account) or account != event.account:
        raise ValueError("Unexpected account")
    payload = event.payload
    if payload["type"] not in ("text", "audio"):
        return None
    if not isinstance(event.message_id, str) or not 0 < len(event.message_id) <= 512:
        raise ValueError("Invalid message ID")
    text = payload.get("body") if payload["type"] == "text" else None
    media_id = payload.get("id") if payload["type"] == "audio" else None
    if payload["type"] == "text":
        if not isinstance(text, str) or not text.strip() or len(text) > 4096:
            raise ValueError("Invalid text")
    elif not isinstance(media_id, str) or not media_id:
        raise ValueError("Missing media ID")
    return Incoming(
        account, event.message_id, normalize_phone(payload["from"]),
        datetime.fromtimestamp(int(payload["timestamp"]), tz=IST), text, media_id,
    )


class MessageProcessor:
    def __init__(self, store: ConversationStore, business, *, gemini=None,
                 media=download_audio, today=None):
        self.store = store
        self.business = business
        self.gemini = gemini or GeminiAudioService()
        self.media = media
        self.today = today or (lambda: datetime.now(IST).date())
        self.threshold = float(os.getenv("GEMINI_MIN_CONFIDENCE", "0.55"))
        if not 0 <= self.threshold <= 1:
            raise ValueError("Invalid confidence threshold")

    def process_message(self, event):
        incoming = read_event(event)
        if incoming is None:
            return "ignored"
        claim = self.store.claim(incoming)
        if not isinstance(claim, Claim):
            return claim
        session = claim.session
        if session.state == "human_handoff":
            return self.store.finish(claim, lambda: Decision(session, None))

        def fail(code):
            return self.store.finish(claim, lambda: handoff(session.model_copy(deep=True), code))

        facts = None
        if command(session, incoming) is None:
            audio = None
            if incoming.media_id:
                try:
                    audio = self.media(incoming.media_id, incoming.account)
                except Exception:
                    # Never store provider errors, signed media URLs or message contents in logs.
                    return fail("media_failed")
            try:
                facts = self.gemini.extract(session.state, text=incoming.text, audio=audio)
            except Exception:
                return fail("extraction_failed")

        def transition():
            try:
                return advance(session.model_copy(deep=True), incoming, facts, self.business,
                               self.today(), self.threshold)
            except Exception:
                raise TransitionFailed from None

        try:
            return self.store.finish(claim, transition)
        except TransitionFailed:
            # The local transaction rolled back. A failed store commit itself must propagate.
            return fail("business_review")


def process_event(event):
    """Backend integration hook. No implicit in-memory fallback or outbound HTTP send."""
    path = os.environ.get("WHATSAPP_CONVERSATION_STORE")
    if not path:
        raise RuntimeError("Configure WHATSAPP_CONVERSATION_STORE before starting the worker")
    return MessageProcessor(import_string(path)(), get_business_adapter()).process_message(event)
