import re
from decimal import Decimal

from shared.commands import check_version
from shared.errors import Problem
from .commands import invalid
from .employees import protect_work
from .models import Employee, Resource, SERVICES, Village


def equipment():
    return list(Resource.objects.exclude(kind="operator").order_by("kind", "code").values(
        "id", "code", "kind", "active", "version"))


def register_unit(actor, pk, data):
    code, kind = data["code"].upper(), data["kind"]
    if kind not in ("tractor", *SERVICES):
        invalid("kind")
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,31}", code) or code.startswith("STAFF-"):
        invalid("code")
    if kind == "tool" and not re.fullmatch(r"(SPR|PMP)[A-Z0-9_-]+", code):
        raise Problem(422, "invalid_code", "Use SPR for sprayers or PMP for pumps followed by a tag.")
    if Resource.objects.filter(code__iexact=code).exists() or Employee.objects.filter(code=code).exists():
        raise Problem(409, "duplicate_reference", "Code already registered.")
    return Resource.objects.create(code=code, kind=kind).pk, "registered"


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
