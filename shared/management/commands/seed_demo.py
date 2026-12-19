import os
from datetime import date, timedelta
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from desk.models import Event
from desk.seed import seed_monsoon
from shared.commands import lock_gate

SEED_TOKEN = UUID("f147c3aa-d0f9-4899-9c1c-61cd7f378a54")


class Command(BaseCommand):
    help = "Create the monsoon example once in a fresh local demo database."

    def add_arguments(self, parser):
        parser.add_argument("--scenario", choices=["monsoon"], required=True)
        parser.add_argument("--day", type=date.fromisoformat)

    def handle(self, *args, **options):
        password = os.getenv("DEMO_PASSWORD", "")
        if os.getenv("DEMO_MODE") != "true" or os.getenv("DHARTI_ENV") != "demo":
            raise CommandError("Seeding is restricted to an explicit demo environment.")
        if not 12 <= len(password.strip()) <= 255:
            raise CommandError("Set a disposable DEMO_PASSWORD of 12 to 255 characters.")
        with transaction.atomic(durable=True):
            lock_gate()
            previous = Event.objects.filter(token=SEED_TOKEN, action="seed_monsoon").first()
            if previous:
                if options["day"] and previous.subject != options["day"].isoformat():
                    raise CommandError("Use a fresh demo database for a different date.")
                self.stdout.write("Monsoon seed already applied.")
                return
            day = options["day"] or timezone.localdate() + timedelta(days=1)
            owner = seed_monsoon(day, password)
            Event.objects.create(actor=owner, token=SEED_TOKEN, action="seed_monsoon",
                                 subject=day.isoformat(), digest="monsoon-v1",
                                 result={"id": 41, "status": "queued"})
        self.stdout.write(f"Monsoon seed ready for {day}.")
