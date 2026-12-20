"""PostgreSQL ConversationStore synchronized through the shared Gate(pk=1) lock."""
from datetime import timedelta
from uuid import uuid4

from django.db import transaction
from django.utils import timezone

from desk.models import WhatsAppConversation, WhatsAppEvent, WhatsAppProcessedMessage
from shared.commands import lock_gate
from .contracts import Claim, Decision, Incoming, Session

STALE_CLAIM_SECONDS = 120


def is_opted_out(account: str, phone: str) -> bool:
    digits = phone.lstrip("+")
    preference = (
        WhatsAppEvent.objects.filter(
            account=account,
            kind="incoming",
            payload__from__in=[digits, "+" + digits],
            payload__body__iregex=r"^\s*(stop|unsubscribe|start)\s*$",
        )
        .order_by("-pk")
        .first()
    )
    if preference and preference.payload.get("body", "").strip().lower() != "start":
        return True
    return False


class DjangoConversationStore:
    def __init__(self):
        self._active = {}

    def claim(self, incoming: Incoming):
        now = timezone.now()
        with transaction.atomic(durable=True):
            lock_gate()
            if is_opted_out(incoming.account, incoming.phone_number):
                return "blocked"
            existing = WhatsAppProcessedMessage.objects.filter(
                account=incoming.account, message_id=incoming.message_id
            ).first()
            if existing and existing.status != "claimed":
                return "duplicate"
            if existing and existing.status == "claimed":
                if existing.created_at > now - timedelta(seconds=STALE_CLAIM_SECONDS):
                    return "duplicate"

            convo, _ = WhatsAppConversation.objects.get_or_create(
                account=incoming.account,
                phone=incoming.phone_number,
                defaults={"session": Session().model_dump(mode="json")},
            )
            if (
                convo.processing_token is not None
                and convo.processing_started_at is not None
                and convo.processing_started_at > now - timedelta(seconds=STALE_CLAIM_SECONDS)
            ):
                return "busy"

            token = uuid4()
            convo.processing_token = token
            convo.processing_started_at = now
            convo.last_message_id = incoming.message_id
            convo.save(update_fields=["processing_token", "processing_started_at", "last_message_id"])

            if existing is None:
                WhatsAppProcessedMessage.objects.create(
                    account=incoming.account,
                    message_id=incoming.message_id,
                    phone=incoming.phone_number,
                    status="claimed",
                )
            else:
                existing.status = "claimed"
                existing.save(update_fields=["status"])

            raw_session = convo.session or {}
            try:
                session = Session.model_validate(raw_session) if raw_session else Session()
            except Exception:
                session = Session()

        claim = Claim(token=str(token), session=session)
        self._active[str(token)] = (incoming.account, incoming.phone_number, incoming.message_id, convo.version)
        return claim

    def finish(self, claim: Claim, transition):
        meta = self._active.pop(claim.token, None)
        if meta is None:
            raise RuntimeError("Unknown conversation claim.")
        account, phone, message_id, expected_version = meta
        with transaction.atomic(durable=True):
            lock_gate()
            convo = WhatsAppConversation.objects.select_for_update().filter(
                account=account, phone=phone
            ).first()
            if (
                convo is None
                or str(convo.processing_token) != claim.token
                or convo.version != expected_version
            ):
                raise RuntimeError("Conversation claim lost.")

            decision: Decision = transition()
            status = "needs_handoff" if decision.error else "done"
            convo.session = decision.session.model_dump(mode="json")
            convo.version += 1
            convo.processing_token = None
            convo.processing_started_at = None
            convo.last_reply = decision.reply or ""
            convo.last_error = decision.error or ""
            convo.save(
                update_fields=[
                    "session", "version", "processing_token", "processing_started_at",
                    "last_reply", "last_error",
                ]
            )
            WhatsAppProcessedMessage.objects.filter(
                account=account, message_id=message_id
            ).update(
                status=status,
                reply=decision.reply or "",
                error=decision.error or "",
            )
            return status
