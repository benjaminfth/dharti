"""Manually process any pending incoming WhatsApp voice/text events."""
import os

from django.core.management.base import BaseCommand

from desk.models import WhatsAppEvent, WhatsAppProcessedMessage
from desk.whatsapp.worker import handle_event


class Command(BaseCommand):
    help = "Process unprocessed incoming WhatsApp voice/text events."

    def add_arguments(self, parser):
        parser.add_argument("--message-id", help="Process a single message ID")
        parser.add_argument("--dry-run", action="store_true", help="Do not send outbound Meta replies")

    def handle(self, *args, **options):
        account = os.getenv("WA_PHONE_ID", "")
        qs = WhatsAppEvent.objects.filter(kind="incoming").order_by("pk")
        if account:
            qs = qs.filter(account=account)
        if options["message_id"]:
            qs = qs.filter(message_id=options["message_id"])
        else:
            done_ids = WhatsAppProcessedMessage.objects.exclude(status="claimed").values_list(
                "message_id", flat=True
            )
            qs = qs.exclude(message_id__in=done_ids)

        noop_submit = lambda claim: ("accepted", f"dryrun-{claim['phone']}")
        processed = 0
        for event in qs:
            if event.payload.get("type") not in ("text", "audio"):
                continue
            status = handle_event(event, submit_fn=noop_submit if options["dry_run"] else None) if options["dry_run"] else handle_event(event)
            self.stdout.write(f"{event.message_id}: {status}")
            processed += 1
        self.stdout.write(f"Processed {processed} event(s).")
