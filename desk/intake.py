import re
from decimal import Decimal, ROUND_HALF_UP

from shared.commands import check_version
from shared.errors import Problem
from .bundles import interval
from .commands import invalid, timestamp
from .models import Deal, EquipmentType, Farmer, Plot, Request, Village, SERVICES

from .catalog import business


def find(model, pk):
    obj = model.objects.filter(pk=pk).first()
    if obj is None:
        raise Problem(404, "not_found", "Record unavailable.")
    return obj


def phone(data):
    if not re.fullmatch(r"\+91[0-9]{10}", data["phone"]):
        invalid("phone")
    return data["phone"]


def capture(_, data):
    if data["channel"] not in ("call", "missed", "voice", "group"):
        invalid("channel")
    phone(data)
    return Request.objects.create(**data).pk, "lead"


def farmer(_, data):
    phone(data)
    find(Village, data["village"])
    if Farmer.objects.filter(phone=data["phone"], village_id=data["village"],
                             name__iexact=data["name"]).exists():
        raise Problem(409, "duplicate_reference", "Select the existing farmer.")
    row = Farmer.objects.create(phone=data["phone"], village_id=data["village"], name=data["name"])
    return row.pk, "created"


def plot(_, data):
    person = find(Farmer, data["farmer"])
    village = find(Village, data["village"])
    if data["unit"] not in ("acre", "bigha") or not re.fullmatch(
            r"[0-9]{1,10}(?:\.[0-9]{1,6})?", data["original"]):
        invalid("original")
    factor = Decimal(1) if data["unit"] == "acre" else village.factor
    if not factor:
        raise Problem(422, "missing_factor", "Confirm the village conversion factor first.")
    original = Decimal(data["original"])
    acres = (original * factor).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    if not 0 < acres < 10**10:
        raise Problem(422, "invalid_measurement", "Check field area.")
    if Plot.objects.filter(farmer=person, village=village, label__iexact=data["label"]).exists():
        raise Problem(409, "duplicate_reference", "Select the existing field.")
    row = Plot.objects.create(farmer=person, village=village, label=data["label"],
                              original=original, unit=data["unit"], factor=factor, acres=acres)
    return row.pk, "created"


def resolve_service(code):
    et = EquipmentType.objects.filter(code=code).first()
    if et is not None:
        if not et.active or not et.bookable:
            invalid("service")
        return et, et.behavior
    if code in SERVICES:
        return None, code
    invalid("service")


def deal(_, data):
    resolve_service(data["service"])
    find(Village, data["village"])
    rate = data["rate"]
    if not re.fullmatch(r"[0-9]{1,14}\.[0-9]{2}", rate) or Decimal(rate) <= 0:
        invalid("rate")
    return Deal.objects.create(name=data["name"], village_id=data["village"],
                               service=data["service"], rate=Decimal(rate)).pk, "created"


def populate_queued_request(row, data, *, followup=False):
    row.service = data["service"]
    et, behavior = resolve_service(row.service)
    if followup and (row.service != "reaper" or data["farmer"] != row.farmer_id
                     or data.get("plot") != row.plot_id or data.get("crop") != row.crop):
        invalid("plot")
    row.farmer = find(Farmer, data["farmer"])
    if row.phone and row.phone != row.farmer.phone:
        raise Problem(422, "invalid_measurement", "Select a farmer with the same contact.")
    row.phone = row.farmer.phone
    if row.service == "tool":
        if "plot" in data or "crop" in data or data.get("tool_type") not in ("SPR", "PMP"):
            invalid("tool_type")
        row.tool_type = data["tool_type"]
    else:
        if not data.get("plot") or not data.get("crop") or "tool_type" in data:
            invalid("plot")
        row.plot = find(Plot, data["plot"])
        if row.plot.farmer_id != row.farmer_id:
            raise Problem(404, "not_found", "Field unavailable.")
        row.crop = data["crop"]
    if "deal" in data:
        agreement = find(Deal, data["deal"])
        village = row.plot.village_id if row.plot_id else row.farmer.village_id
        if (followup or agreement.service != row.service or agreement.village_id != village
                or "rate" in data):
            raise Problem(422, "invalid_measurement", "Choose a deal for this service and village.")
        row.deal = agreement
        row.rate = agreement.rate
    elif behavior == "reaper":
        if not re.fullmatch(r"[0-9]{1,14}\.[0-9]{2}", data.get("rate", "")) or Decimal(data["rate"]) <= 0:
            invalid("rate")
        row.rate = Decimal(data["rate"])
    elif "rate" in data:
        invalid("rate")
    elif et is not None and et.rate is not None:
        row.rate = et.rate
    else:
        row.rate = Decimal(getattr(business(), behavior))
    row.desired, row.latest = timestamp(data["desired"]), timestamp(data["latest"])
    row.travel, row.duration = data["travel"], data["duration"]
    interval(row, row.desired)
    row.state = "queued"
    return row


def queue(row, data):
    check_version(row, data["version"])
    followup = row.state == "queued" and row.parent_id and not row.rate
    if row.state != "lead" and not followup:
        raise Problem(409, "already_closed", "This request is no longer open for intake.")
    if row.channel == "portal" and row.farmer_id != data["farmer"]:
        raise Problem(422, "invalid_measurement", "Keep the verified portal farmer.")
    populate_queued_request(row, data, followup=followup)
    row.version += 1
    row.save()
    return row.pk, row.state


def add_request(_, data):
    row = Request(channel="call", version=1)
    populate_queued_request(row, data)
    row.save()
    return row.pk, row.state
