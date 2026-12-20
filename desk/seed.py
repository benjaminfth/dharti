"""Synthetic monsoon fixtures. Called only by the gated demo command."""
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.contrib.auth.models import Group, User
from django.core.management.base import CommandError
from django.db import connection
from django.utils import timezone

from .models import Deal, Farmer, Plot, Request, Resource, Slot, Village


def insert_fixtures(model, objects):
    """Allocate stable fixture keys and advance the sequence without rewinding it."""
    for index, obj in enumerate(objects, 1):
        obj.pk = index
    model.objects.bulk_create(objects)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT setval(seq, GREATEST(nextval(seq), %s)) "
            "FROM (SELECT pg_get_serial_sequence(%s, 'id')::regclass AS seq) s",
            [len(objects), model._meta.db_table],
        )


def seed_staff(password):
    roles = {name: Group.objects.create(name=name) for name in "DOFM"}
    staff = {"dispatcher": "D", "owner": "O", "mechanic": "M"}
    staff.update({f"operator{i:02}": "F" for i in range(1, 11)})
    users = {}
    for name, role in staff.items():
        user = User.objects.create_user(username=name, password=password)
        user.groups.add(roles[role])
        users[name] = user
    return users


def seed_resources(users):
    resources = []
    # T01 = 1, R04 = 12, OP01 = 26 in the shared reservation example.
    for kind, prefix, count in [
        ("tractor", "T", 8), ("rotavator", "R", 4), ("drill", "D", 5),
        ("combine", "C", 2), ("reaper", "RP", 2), ("tool", "SPR", 4),
        ("operator", "OP", 10), ("tool", "PMP", 2),
    ]:
        for index in range(1, count + 1):
            operator = users[f"operator{index:02}"] if kind == "operator" else None
            resources.append(Resource(code=f"{prefix}{index:02}", kind=kind, operator=operator))
    resources.extend(Resource(code=code, kind="tool") for code in ("SPR05", "SPR06"))
    insert_fixtures(Resource, resources)


def seed_directory():
    villages = [Village(district="Indore", name="Simrol" if i == 1 else f"Village {i:02}",
                        factor=Decimal("0.25") if i == 1 else None) for i in range(1, 41)]
    insert_fixtures(Village, villages)
    farmers = [Farmer(name="Ram" if i == 1 else f"Farmer {i:04}",
                      phone=f"+91{i + 40:010}", village_id=(i - 1) % 40 + 1)
               for i in range(1, 1201)]
    insert_fixtures(Farmer, farmers)
    plots = []
    for farmer in farmers[:801:40]:
        original = Decimal("12")
        factor = villages[0].factor
        acres = (original * factor).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
        plots.append(Plot(farmer=farmer, village=villages[0], label="North",
                          unit="bigha", original=original, factor=factor, acres=acres))
    insert_fixtures(Plot, plots)
    return farmers, plots


def seed_requests(day, farmers, plots):
    start = timezone.make_aware(datetime.combine(day, time(6)))
    deal = Deal.objects.create(village_id=1, name="Simrol sowing", service="drill",
                               rate=Decimal("850.00"))
    records = [Request(channel="missed", phone=farmers[1].phone,
                       created_at=start - timedelta(days=3))]
    for index in range(1, 21):
        desired = start + timedelta(days=index % 5)
        plot = plots[index]
        records.append(Request(
            channel="group", phone=plot.farmer.phone, farmer=plot.farmer, plot=plot,
            crop="soybean", service="drill", deal=deal, rate=deal.rate,
            desired=desired, latest=desired + timedelta(hours=8), duration=120,
            travel=30, state="queued", version=2,
        ))
    records.extend(Request(channel="call", phone=f.phone) for f in farmers[2:21])
    ram = farmers[0]
    records.append(Request(
        channel="missed", phone=ram.phone, farmer=ram, plot=plots[0], crop="soybean",
        service="rotavator", rate=Decimal("1000.00"), desired=start,
        latest=start + timedelta(hours=4), duration=240, travel=30, state="queued", version=2,
    ))
    for farmer in [*farmers[21:59], plots[10].farmer, ram]:
        records.append(Request(
            channel="call", phone=farmer.phone, farmer=farmer, service="tool",
            tool_type="SPR", rate=Decimal("300.00"), desired=start,
            latest=start + timedelta(days=2), duration=1440, travel=0, state="queued", version=2,
        ))
    insert_fixtures(Request, records)
    Slot.objects.bulk_create([
        Slot(resource_id=resource, reason="leave", start=start - timedelta(hours=6),
             end=start + timedelta(hours=18)) for resource in (34, 35)
    ])


def seed_monsoon(day, password):
    if any(model.objects.exists() for model in
           (User, Group, Village, Farmer, Resource, Request, Slot, Deal)):
        raise CommandError("Use a separate empty demo database.")
    users = seed_staff(password)
    seed_resources(users)
    seed_requests(day, *seed_directory())
    return users["owner"]
