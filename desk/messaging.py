"""Claim in PostgreSQL, deliver outside the gate, then reconcile the provider ID."""
import os
import time
from uuid import uuid4

from shared.errors import Problem
from .models import Notice, WhatsAppEvent
from .notices import claim_notice, record_result
from .whatsapp import cloud


def configured():
    return all(os.getenv(k) for k in ("WA_ACCESS_TOKEN", "WA_GRAPH_VERSION", "WA_PHONE_ID"))


def incoming():
    return WhatsAppEvent.objects.filter(account=os.getenv("WA_PHONE_ID", ""), kind="incoming")


def window(recipient):
    digits = recipient.lstrip("+")
    allowed = {item.strip().lstrip("+") for item in
               (os.getenv("WA_ALLOWED_PHONES") or os.getenv("DEMO_PHONE", "")).split(",")}
    thread = incoming().filter(payload__from__in=[digits, "+" + digits]).order_by("-pk")
    latest = thread.first()
    if not digits or digits not in allowed or not latest:
        return False, False
    preference = thread.filter(payload__body__iregex=r"^\s*(stop|unsubscribe|start)\s*$").first()
    if preference and preference.payload["body"].strip().lower() != "start":
        return False, False
    try:
        return True, 0 <= time.time() - int(latest.payload["timestamp"]) < 86400
    except (ValueError, TypeError, KeyError):
        return False, False


def transmit(actor, pk, recipient, body, *, reference=None, audio=None):
    allowed, recent = window(recipient)
    claim = dict(phone=recipient.lstrip("+"), verified=allowed, consent=allowed,
                 authorized=allowed, opted_out=not allowed, in_window=recent,
                 type="text", body=body, reply_to=reference)
    if not recent and not reference and os.getenv("WA_STATUS_TEMPLATE"):
        claim.update(type="template", approved=True, name=os.environ["WA_STATUS_TEMPLATE"],
                     language=os.getenv("WA_TEMPLATE_LANGUAGE", "en_US"), parameters=[body])
    state, sid = "failed", None
    if allowed and configured() and (recent or claim["type"] == "template"):
        try:
            if audio:
                claim.update(type="audio", media_id=cloud.upload_voice(audio), voice=True)
        except Exception:
            pass  # Media upload cannot deliver a message.
        else:
            try:
                outcome, sid = cloud.submit(claim)
                state = {"accepted": "queued", "uncertain": "uncertain"}.get(outcome, "failed")
            except Exception:
                state = "uncertain"
    result = record_result(actor, uuid4(), pk, state, sid)
    if sid:
        from .inbox import reconcile
        reconcile(sid)
    return result


def deliver(actor, token, pk):
    claim = claim_notice(actor, token, pk)
    if "recipient" not in claim:
        return claim
    return transmit(actor, pk, claim["recipient"], claim["body"])


def notify(actor, request_id, version):
    if not configured():
        return
    notice = Notice.objects.filter(request_id=request_id, state="pending",
                                   key__startswith=f"booking:{request_id}:{version}:").first()
    if notice:
        try:
            deliver(actor, uuid4(), notice.pk)
        except Problem:
            # Concurrent claim or stale status. Never resend an ambiguous submission.
            return
