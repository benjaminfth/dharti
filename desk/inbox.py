from django.db import transaction

from .models import WhatsAppEvent


@transaction.atomic
def record_events(account, events):
    new_incoming = []
    for mid, kind, payload in sorted(events, key=lambda event: event[:2]):
        _, created = WhatsAppEvent.objects.get_or_create(
            account=account, message_id=mid, kind=kind, defaults={"payload": payload}
        )
        if kind.startswith("status."):
            reconcile(mid)
        elif created and kind == "incoming" and payload.get("type") in ("text", "audio"):
            new_incoming.append(mid)
    if new_incoming:
        from .whatsapp.worker import dispatch_incoming
        dispatch_incoming(account, new_incoming)


@transaction.atomic
def reconcile(mid):
    import os
    from django.utils import timezone
    from shared.commands import lock_gate
    from .models import Notice
    from .notices import NEXT

    lock_gate()
    row = Notice.objects.filter(sid=mid).first()
    if not row:
        return
    events = WhatsAppEvent.objects.filter(account=os.getenv("WA_PHONE_ID", ""), message_id=mid)
    for kind in events.order_by("pk").values_list("kind", flat=True):
        state = kind.removeprefix("status.")
        if state in NEXT.get(row.state, ()):
            row.state = state
            if not row.sent and state in ("sent", "delivered", "read"):
                row.sent = timezone.now()
            row.save(update_fields=["sent", "state"])
