import os
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from uuid import UUID

from django.contrib.auth.models import User
from PIL import Image
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from desk.models import Event, Farmer, Plot, Request, Resource, Slot
from field.models import Job, Machine
from ledger.models import Charge, Receipt
from shared.commands import lock_gate

SEED_TOKEN = UUID("b4d8c6a1-f1a9-4e36-86ce-36b3f85215b7")
PREFIX = "fixture_farmer_"


class Command(BaseCommand):
    help = "Add payment and rental examples to the local quick-login farmer."

    def handle(self, *args, **options):
        if os.getenv("DEMO_MODE") != "true" or os.getenv("DHARTI_ENV") != "demo":
            raise CommandError("Farmer fixtures are restricted to an explicit demo environment.")
        try:
            user = User.objects.get(username="demo_farmer", is_active=True, groups__name="Farmer")
            farmer = Farmer.objects.get(user=user)
            plot = Plot.objects.filter(farmer=farmer).first()
            if not plot:
                raise CommandError("The quick-login farmer must have a field before seeding examples.")
        except (User.DoesNotExist, Farmer.DoesNotExist):
            raise CommandError("Create the linked demo_farmer account first.") from None

        with transaction.atomic(durable=True):
            lock_gate()
            if Event.objects.filter(actor=user, token=SEED_TOKEN, action="seed_farmer_portal_examples").exists():
                self.stdout.write("Farmer portal examples already seeded.")
                return
            now = timezone.now()
            start = now.replace(second=0, microsecond=0) + timedelta(days=2)
            end = start + timedelta(hours=5)
            completed_start = now - timedelta(days=4)
            completed_end = completed_start + timedelta(hours=3)
            active_start = now - timedelta(minutes=45)

            def booking(suffix, state, service="rotavator", desired=start, latest=end):
                return Request.objects.create(
                    farmer=farmer, plot=plot, phone=farmer.phone, channel="portal",
                    crop="Soybean", service=service, rate=Decimal("1000.00"),
                    desired=desired, latest=latest, duration=180, travel=30,
                    state=state, note=PREFIX + suffix,
                )

            def proof():
                image = BytesIO()
                Image.new("RGB", (8, 8), "#52734d").save(image, format="JPEG")
                return image.getvalue()

            pending_dispatch = booking("awaiting_dispatch", "queued")
            upcoming = booking("upcoming", "reserved")
            Request.objects.filter(pk=upcoming.pk).update(version=2)
            upcoming.refresh_from_db()

            machine_resource = Resource.objects.filter(kind="tractor", active=True,
                machine__job__isnull=True).order_by("pk").first()
            operator_resource = Resource.objects.filter(kind="operator", active=True,
                operator__is_active=True).exclude(operator__job__state="running").order_by("pk").first()
            if not machine_resource or not operator_resource:
                raise CommandError("An active tractor and operator are required for sample rentals.")
            machine, _ = Machine.objects.get_or_create(resource=machine_resource,
                                                        defaults={"meter": Decimal("100.00")})
            running_request = booking("active", "running")
            running_job = Job.objects.create(request=running_request, operator=operator_resource.operator,
                machine=machine, start=active_start, initial=machine.meter, state="running")
            Slot.objects.create(request=running_request, resource=machine_resource, reason="booking",
                start=active_start-timedelta(minutes=30), end=now+timedelta(hours=2))
            Slot.objects.create(request=running_request, resource=operator_resource, reason="booking",
                start=active_start-timedelta(minutes=30), end=now+timedelta(hours=2))

            completed_request = booking("completed", "done", desired=completed_start,
                                        latest=completed_end+timedelta(hours=1))
            completed_job = Job.objects.create(request=completed_request,
                operator=operator_resource.operator, machine=machine, start=completed_start,
                end=completed_end, initial=Decimal("100.000000"), final=Decimal("103.000000"),
                idle=Decimal("0"), acres=Decimal("2.000000"), assent=completed_end,
                photo=proof(), state="signed")
            charge_paid = Charge.objects.create(request=completed_request, job=completed_job,
                machine=machine, village=farmer.village, kind="work", quantity=Decimal("2.000000"),
                rate=Decimal("1000.00"), amount=Decimal("2000.00"), unit="acre")
            Receipt.objects.create(charge=charge_paid, actor=user, method="upi",
                                   amount=Decimal("2000.00"), reference="DEMO-PAID-001")

            partial_request = booking("partial_payment", "done", desired=completed_start-timedelta(days=2),
                                      latest=completed_end-timedelta(days=2)+timedelta(hours=1))
            partial_start = completed_start-timedelta(days=2)
            partial_end = partial_start+timedelta(hours=2)
            partial_job = Job.objects.create(request=partial_request,
                operator=operator_resource.operator, machine=machine, start=partial_start, end=partial_end,
                initial=Decimal("200.000000"), final=Decimal("202.000000"), idle=Decimal("0"),
                acres=Decimal("1.000000"), assent=partial_end, photo=proof(), state="signed")
            charge_pending = Charge.objects.create(request=partial_request, job=partial_job,
                machine=machine, village=farmer.village, kind="work", quantity=Decimal("1.000000"),
                rate=Decimal("1500.00"), amount=Decimal("1500.00"), unit="acre")
            Receipt.objects.create(charge=charge_pending, actor=user, method="cash",
                                   amount=Decimal("500.00"), reference=None)

            Event.objects.create(actor=user, token=SEED_TOKEN, digest="farmer-portal-examples-v1",
                action="seed_farmer_portal_examples", subject=f"farmer:{farmer.pk}",
                result={"status":"created", "requests":[pending_dispatch.pk, upcoming.pk,
                    running_request.pk, completed_request.pk, partial_request.pk],
                    "charges":[charge_paid.pk, charge_pending.pk], "jobs":[running_job.pk]})
        self.stdout.write("Farmer portal examples ready: queued, upcoming, active, completed, paid and partly paid.")
