"""Optional live simulation command for generating incremental demo ERP activity."""
from datetime import timedelta
from decimal import Decimal
import random
import time

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db.models import Sum
from django.utils import timezone

from desk.models import Farmer, Plot, Request
from field.fleet_services import sync_alerts
from field.models import Fill, Machine
from ledger.models import Charge, Receipt


class Command(BaseCommand):
    help = "Simulate safe incremental demo activity (no real payments or external messages)."

    def add_arguments(self, parser):
        parser.add_argument("--steps", type=int, default=3, help="Number of simulation events to generate.")
        parser.add_argument("--interval", type=float, default=0.0, help="Seconds to sleep between events.")

    def handle(self, *args, **options):
        rng = random.Random()
        farmers = list(Farmer.objects.select_related("village"))
        if not farmers:
            self.stderr.write("No farmers found. Run seed_realistic_demo first.")
            return
        dispatcher = User.objects.filter(groups__name="D").first() or User.objects.first()
        operator = User.objects.filter(groups__name="F", is_active=True).first() or dispatcher
        machines = list(Machine.objects.filter(resource__kind__in=("tractor", "combine")))

        for step in range(max(1, options["steps"])):
            action = rng.choice(["booking", "payment", "fuel"])
            if action == "booking":
                farmer = rng.choice(farmers)
                plot = Plot.objects.filter(farmer=farmer).first()
                start = timezone.now() + timedelta(days=rng.randint(1, 5))
                req = Request.objects.create(
                    farmer=farmer, phone=farmer.phone, plot=plot, crop="wheat",
                    channel="call", service="rotavator",
                    desired=start, latest=start + timedelta(hours=6),
                    duration=120, travel=30, rate=Decimal("1000.00"), state="queued",
                    note="Simulated demo booking",
                )
                self.stdout.write(f"[{step + 1}] Created queued booking #{req.pk} for {farmer.name}")
            elif action == "payment":
                unpaid = (
                    Charge.objects.annotate(paid=Sum("receipt__amount", default=Decimal("0.00")))
                    .order_by("id")
                )
                target = next((c for c in unpaid if c.paid < c.amount), None)
                if target:
                    due = target.amount - target.paid
                    pay = (due * Decimal("0.5")).quantize(Decimal("0.01")) if due > Decimal("200.00") else due
                    Receipt.objects.create(charge=target, actor=dispatcher, method="cash", amount=pay)
                    self.stdout.write(f"[{step + 1}] Recorded simulated cash payment ₹{pay} on Charge #{target.pk}")
                else:
                    self.stdout.write(f"[{step + 1}] No unpaid charges available for simulated payment")
            else:
                if machines:
                    m = rng.choice(machines)
                    litres = Decimal(rng.choice(["5", "10", "15"]))
                    cost = (litres * Decimal("92.50")).quantize(Decimal("0.01"))
                    Fill.objects.create(
                        machine=m, recorded_by=operator, litres=litres, cost=cost,
                        unit_price=Decimal("92.50"), fueled_at=timezone.now(),
                        meter_reading=m.meter, note="Simulated refill",
                    )
                    sync_alerts(m)
                    self.stdout.write(f"[{step + 1}] Recorded simulated fuel refill {litres}L (₹{cost}) on {m.resource.code}")
            if options["interval"] > 0 and step + 1 < options["steps"]:
                time.sleep(options["interval"])
