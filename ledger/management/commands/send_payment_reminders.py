"""Idempotent scheduled payment reminder sweep.

Run via cron / systemd timer / Task Scheduler:
    python manage.py send_payment_reminders
    python manage.py send_payment_reminders --dry-run
"""
import json

from django.core.management.base import BaseCommand

from ledger.reminders import run_automated_reminders


class Command(BaseCommand):
    help = "Evaluate reminder policy and queue eligible WhatsApp payment reminders."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Preview eligible reminders without saving.")
        parser.add_argument("--force", action="store_true", help="Run even if policy enabled flag is false.")

    def handle(self, *args, **options):
        result = run_automated_reminders(dry_run=options["dry_run"], force_enabled=options["force"])
        self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))
