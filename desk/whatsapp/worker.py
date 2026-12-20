"""Background worker & Meta outbound sender for incoming WhatsApp voice/text events."""
import logging
import os
import sys
import threading
from uuid import uuid4

from django.db import close_old_connections, transaction
from django.utils import timezone

from desk.messaging import configured as wa_configured, window
from desk.models import Notice, WhatsAppEvent, WhatsAppProcessedMessage
from shared.commands import lock_gate
from . import cloud
from .processor import process_event

logger = logging.getLogger(__name__)


def agent_configured() -> bool:
    return bool(
        wa_configured()
        and os.getenv("GEMINI_API_KEY")
        and os.getenv("GEMINI_MODEL")
    )


def auto_process_enabled() -> bool:
    explicit = os.getenv("WHATSAPP_AUTO_PROCESS", "").strip().lower()
    if explicit in ("false", "0", "no"):
        return False
    if explicit in ("true", "1", "yes"):
        return agent_configured()
    # Avoid spawning background threads during automated Django test runs.
    if "test" in sys.argv:
        return False
    return agent_configured()


def send_reply(account: str, message_id: str, recipient: str, body: str, *, reference: str | None = None,
               submit_fn=cloud.submit):
    """Send an automated reply via Meta Cloud API outside any DB lock and record a Notice."""
    if not body:
        return None
    allowed, recent = window(recipient)
    if not allowed or not recent:
        logger.warning("WhatsApp reply blocked (allowlist/opt-out/window) for event %s", message_id)
        return None

    claim = {
        "phone": recipient.lstrip("+"),
        "verified": True,
        "consent": True,
        "authorized": True,
        "opted_out": False,
        "in_window": True,
        "type": "text",
        "body": body[:4096],
        "reply_to": reference,
    }
    notice_key = f"auto:{account}:{message_id}"
    with transaction.atomic(durable=True):
        lock_gate()
        notice, created = Notice.objects.get_or_create(
            key=notice_key,
            defaults={
                "kind": "reply",
                "recipient": recipient.lstrip("+"),
                "body": body[:4096],
                "state": "sending",
            },
        )
        if not created:
            return notice.state

    try:
        outcome, sid = submit_fn(claim)
        state = {"accepted": "queued", "uncertain": "uncertain"}.get(outcome, "failed")
    except Exception:
        state, sid = "uncertain", None

    with transaction.atomic(durable=True):
        lock_gate()
        notice.state = state
        if sid:
            notice.sid = sid
        if state in ("sent", "delivered", "read") and not notice.sent:
            notice.sent = timezone.now()
        notice.save(update_fields=["state", "sid", "sent"])
        WhatsAppProcessedMessage.objects.filter(
            account=account, message_id=message_id
        ).update(notice=notice)
        # If this message triggered a confirmed WhatsApp booking, link the confirmation
        # Notice with the delivered sid so status webhooks reconcile and /messages/ won't
        # offer a duplicate manual send.
        from desk.models import Event
        booking_event = Event.objects.filter(
            action="wa_create_booking",
            digest=f"wa:{account}:{message_id}:book",
        ).first()
        if booking_event and booking_event.result.get("notice"):
            booking_notice = Notice.objects.filter(pk=booking_event.result["notice"]).first()
            if booking_notice:
                notice.request_id = booking_event.result["id"]
                notice.save(update_fields=["request_id"])
                if state in ("queued", "sent", "delivered", "read", "uncertain"):
                    booking_notice.state = "suppressed"
                    booking_notice.save(update_fields=["state"])
    if sid:
        from desk.inbox import reconcile
        reconcile(sid)
    return state


def handle_event(event: WhatsAppEvent, *, processor=None, submit_fn=cloud.submit):
    """Process one WhatsAppEvent end-to-end and deliver the reply outside DB locks."""
    if event.kind != "incoming" or event.payload.get("type") not in ("text", "audio"):
        return "ignored"
    if processor is None:
        from .adapters import get_business_adapter
        from .django_store import DjangoConversationStore
        from .processor import MessageProcessor
        store_path = os.getenv("WHATSAPP_CONVERSATION_STORE")
        if store_path:
            status = process_event(event)
        else:
            status = MessageProcessor(DjangoConversationStore(), get_business_adapter()).process_message(event)
    else:
        status = processor.process_message(event)
    if status in ("done", "needs_handoff"):
        record = WhatsAppProcessedMessage.objects.filter(
            account=event.account, message_id=event.message_id
        ).first()
        if record and record.reply:
            send_reply(
                event.account,
                event.message_id,
                record.phone,
                record.reply,
                reference=event.message_id,
                submit_fn=submit_fn,
            )
    return status


def _run_batch(account: str, message_ids: list[str]):
    close_old_connections()
    try:
        events = (
            WhatsAppEvent.objects.filter(
                account=account, kind="incoming", message_id__in=message_ids
            )
            .order_by("pk")
        )
        for event in events:
            try:
                handle_event(event)
            except Exception:
                logger.exception("Failed processing WhatsApp event %s", event.message_id)
    finally:
        close_old_connections()


def dispatch_incoming(account: str, message_ids: list[str]):
    if not message_ids or not auto_process_enabled():
        return
    ids = list(message_ids)

    def spawn():
        thread = threading.Thread(
            target=_run_batch,
            args=(account, ids),
            name=f"wa-worker-{uuid4().hex[:8]}",
            daemon=True,
        )
        thread.start()

    transaction.on_commit(spawn)
