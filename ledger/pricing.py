"""Decimal pricing for proposed or signed work."""
from decimal import Decimal, ROUND_HALF_UP

from shared.errors import Problem

PAISE = Decimal("0.01")
MAX_INR = Decimal("100000000000000")
AREA_SERVICES = {"drill", "combine", "reaper"}
HOUR_SERVICES = {"tractor", "rotavator"}


def service_behavior(service):
    if service in HOUR_SERVICES or service in AREA_SERVICES or service == "tool":
        return service
    if not service:
        return None
    from desk.models import EquipmentType
    return EquipmentType.objects.filter(code=service).values_list("behavior", flat=True).first()


def work_quote(*, initial, final, idle, acres, service, rate):
    behavior = service_behavior(service)
    if behavior in HOUR_SERVICES:
        quantity, unit = final - initial - idle, "hour"
    elif behavior in AREA_SERVICES:
        quantity, unit = acres, "acre"
    else:
        raise Problem(422, "invalid_measurement", "This service cannot be quoted as work.")
    if rate is None or rate <= 0 or quantity <= 0:
        raise Problem(422, "invalid_measurement", "Confirm valid measurements and an agreed rate.")
    amount = (quantity * rate).quantize(PAISE, rounding=ROUND_HALF_UP)
    if amount >= MAX_INR:
        raise Problem(422, "invalid_measurement", "Quote exceeds the supported amount.")
    return {"quantity": f"{quantity:.6f}", "unit": unit,
            "rate": f"{rate:.2f}", "amount": f"{amount:.2f}"}
