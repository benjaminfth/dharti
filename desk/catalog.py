import re

from shared.commands import check_version
from shared.errors import Problem
from .commands import invalid
from .employees import protect_work
from .models import Employee, Resource, SERVICES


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
