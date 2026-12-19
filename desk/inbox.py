from django.db import transaction

from .models import WhatsAppEvent


@transaction.atomic
def record_events(account, events):
    for mid, kind, payload in sorted(events, key=lambda event: event[:2]):
        WhatsAppEvent.objects.get_or_create(
            account=account, message_id=mid, kind=kind, defaults={"payload": payload}
        )
