import re
from decimal import Decimal

from django.db.models import Q

from shared.commands import check_version
from shared.errors import Problem
from .commands import invalid
from .employees import protect_work
from .models import Business, Employee, EquipmentType, EQUIPMENT_BEHAVIORS, Resource, Village


def equipment_types():
    return [
        {
            "id": row["id"], "code": row["code"], "name": row["name"],
            "behavior": row["behavior"], "position": row["position"], "active": row["active"],
            "bookable": row["bookable"], "requires_tractor": row["requires_tractor"],
            "requires_operator": row["requires_operator"],
            "rate": str(row["rate"]) if row["rate"] is not None else "",
            "version": row["version"],
        }
        for row in EquipmentType.objects.values(
            "id", "code", "name", "behavior", "position", "active",
            "bookable", "requires_tractor", "requires_operator", "rate", "version"
        )
    ]


def matches_equipment_type(code):
    return Q(equipment_type_id=code) | Q(equipment_type__isnull=True, kind=code)


def validate_type_name(name):
    if len(name) > 80:
        invalid("name")


def validate_type_bundle(behavior, requires_tractor, rate_raw):
    if requires_tractor and behavior not in ("rotavator", "drill"):
        raise Problem(422, "invalid_measurement", "Only rotavator and seed drill types can require a tractor.")
    if rate_raw == "":
        return None
    if not re.fullmatch(r"[0-9]{1,14}\.[0-9]{2}", rate_raw) or Decimal(rate_raw) <= 0:
        raise Problem(422, "invalid_measurement", "Rates must be positive with two decimal places.")
    return Decimal(rate_raw)


def create_equipment_type(actor, pk, data):
    code = data["code"]
    validate_type_name(data["name"])
    if code == "operator" or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", code):
        invalid("code")
    behavior = data["behavior"]
    if behavior not in EQUIPMENT_BEHAVIORS:
        invalid("behavior")
    bookable = data.get("bookable", True)
    requires_tractor = data.get("requires_tractor", behavior in ("rotavator", "drill"))
    requires_operator = data.get("requires_operator", behavior != "tool")
    rate = validate_type_bundle(behavior, requires_tractor, data.get("rate", ""))
    if EquipmentType.objects.filter(code=code).exists():
        raise Problem(409, "duplicate_reference", "Equipment type code already registered.")
    return EquipmentType.objects.create(
        code=code, name=data["name"], behavior=behavior, position=data["position"],
        bookable=bookable, requires_tractor=requires_tractor,
        requires_operator=requires_operator, rate=rate,
    ).pk, "created"


def update_equipment_type(actor, pk, data):
    row = EquipmentType.objects.filter(pk=pk).first()
    if row is None:
        raise Problem(404, "not_found", "Equipment type unavailable.")
    check_version(row, data["version"])
    validate_type_name(data["name"])
    if row.active and not data["active"]:
        for unit in Resource.objects.filter(matches_equipment_type(row.code)):
            protect_work(unit)
    requires_tractor = data.get("requires_tractor", row.requires_tractor)
    rate_raw = data["rate"] if "rate" in data else (str(row.rate) if row.rate is not None else "")
    row.rate = validate_type_bundle(row.behavior, requires_tractor, rate_raw)
    row.name = data["name"]
    row.position = data["position"]
    row.active = data["active"]
    row.bookable = data.get("bookable", row.bookable)
    row.requires_tractor = requires_tractor
    row.requires_operator = data.get("requires_operator", row.requires_operator)
    row.version += 1
    row.save(update_fields=[
        "name", "position", "active", "bookable",
        "requires_tractor", "requires_operator", "rate", "version",
    ])
    return pk, "updated"


def equipment():
    return [{"id": row.pk, "code": row.code, "kind": row.kind, "equipment_type": row.type_code,
             "active": row.active, "version": row.version}
            for row in Resource.objects.exclude(kind="operator").order_by("code")]


def register_unit(actor, pk, data):
    code = data["code"].upper()
    equipment_type = EquipmentType.objects.filter(code=data["kind"], active=True).first()
    if equipment_type is None:
        raise Problem(422, "invalid_measurement", "Choose an active equipment type.",
                      {"kind": "This type is unavailable."})
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,31}", code) or code.startswith("STAFF-"):
        invalid("code")
    if equipment_type.behavior == "tool" and not re.fullmatch(r"(SPR|PMP)[A-Z0-9_-]+", code):
        raise Problem(422, "invalid_code", "Use SPR for sprayers or PMP for pumps followed by a tag.")
    if Resource.objects.filter(code__iexact=code).exists() or Employee.objects.filter(code=code).exists():
        raise Problem(409, "duplicate_reference", "Code already registered.")
    return Resource.objects.create(code=code, kind=equipment_type.behavior,
                                   equipment_type=equipment_type).pk, "registered"


def activate_unit(actor, pk, data):
    unit = Resource.objects.exclude(kind="operator").filter(pk=pk).first()
    if not unit:
        raise Problem(404, "not_found", "Equipment unavailable.")
    check_version(unit, data["version"])
    if not data["active"]:
        protect_work(unit)
    unit.active = data["active"]
    unit.version += 1
    unit.save(update_fields=["active", "version"])
    return pk, "active" if unit.active else "disabled"


def villages():
    return [{"id": v.pk, "name": v.name, "district": v.district, "version": v.version,
             "factor": str(v.factor) if v.factor else ""}
            for v in Village.objects.order_by("district", "name")]


def save_village(actor, pk, data):
    factor = data["factor"]
    if factor and (not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,6})?", factor) or Decimal(factor) <= 0):
        raise Problem(422, "invalid_measurement", "Use a positive conversion factor or leave it blank.")
    if pk:
        village = Village.objects.filter(pk=pk).first()
        if not village:
            raise Problem(404, "not_found", "Village unavailable.")
        check_version(village, data["version"])
        village.version += 1
    else:
        if Village.objects.filter(name__iexact=data["name"], district__iexact=data["district"]).exists():
            raise Problem(409, "duplicate_reference", "Village already registered.")
        village = Village(name=data["name"], district=data["district"])
    village.factor = Decimal(factor) if factor else None
    village.save()
    return village.pk, "saved"


STANDARD = ("tractor", "rotavator", "drill", "combine", "tool")


def business():
    return Business.objects.filter(pk=1).first() or Business(pk=1)


def terms():
    row = business()
    return {"name": row.name, "phone": row.phone, "version": row.version,
            **{key: str(getattr(row, key)) for key in STANDARD}}


def update_business(actor, pk, data):
    row = business()
    check_version(row, data["version"])
    if len(data["name"]) > 150:
        invalid("name")
    if data["phone"] and not re.fullmatch(r"\+91[0-9]{10}", data["phone"]):
        invalid("phone")
    row.name = data["name"]
    row.phone = data["phone"]
    for key in STANDARD:
        if key not in data:
            continue
        amount = data[key]
        if not re.fullmatch(r"[0-9]{1,14}\.[0-9]{2}", amount) or Decimal(amount) <= 0:
            raise Problem(422, "invalid_measurement", "Rates must be positive with two decimal places.")
        setattr(row, key, Decimal(amount))
    row.version += 1
    row.save()
    return row.pk, "updated"
