"""Persist the charge and wage from signed measurements under the write gate."""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction

from ledger.models import Charge, Wage
from field.models import Loan
from ledger.pricing import MAX_INR, PAISE, service_behavior, work_quote
from shared.errors import Problem


def post_work(visit):
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Post work inside the visit completion transaction.")
    booking = visit.request
    if visit.state != "signed" or booking.state != "done":
        raise Problem(409, "already_closed", "Only signed and completed work can be posted.")
    terms = work_quote(initial=visit.initial, final=visit.final, idle=visit.idle,
                       acres=visit.acres, service=booking.service, rate=booking.rate)
    Charge.objects.create(
        request=booking, job=visit, machine_id=visit.machine_id, village_id=booking.plot.village_id,
        quantity=Decimal(terms["quantity"]), rate=Decimal(terms["rate"]), amount=Decimal(terms["amount"]),
        unit=terms["unit"],
    )
    accrue_wage(visit)


def accrue_wage(visit):
    """Accrue gross meter hours on signed or interrupted work in the caller's gate."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Accrue wages inside the visit transaction.")
    if visit.state not in ("signed", "interrupted") or visit.final is None:
        raise Problem(409, "already_closed", "Only closed visits accrue wages.")
    hours = visit.final - visit.initial
    if hours < 0:
        raise Problem(422, "invalid_measurement", "Gross meter hours cannot be negative.")
    try:
        wage_rate = Decimal(settings.WAGE_RATE)
        if not wage_rate.is_finite() or not 0 < wage_rate < MAX_INR:
            raise InvalidOperation
        if wage_rate != wage_rate.quantize(PAISE):
            raise InvalidOperation
        wage_amount = (hours * wage_rate).quantize(PAISE, rounding=ROUND_HALF_UP)
        if wage_amount >= MAX_INR:
            raise InvalidOperation
    except (InvalidOperation, TypeError, ValueError):
        raise Problem(503, "unavailable", "Wage rate is unavailable for this visit.") from None

    Wage.objects.create(job=visit, hours=hours, rate=wage_rate, amount=wage_amount)


def post_tool(loan):
    """Post booked and late hire from returned loans in the caller's gate."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Post tool inside the return transaction.")
    booking = loan.request
    if service_behavior(booking.service) != "tool" or booking.state != "done" or loan.returned is None:
        raise Problem(409, "already_closed", "Only returned tools can be posted.")
    loans = list(Loan.objects.filter(request=booking).order_by("pk"))
    expected = int(booking.requested_quantity or 1)
    if len(loans) != expected or any(item.returned is None for item in loans):
        raise Problem(409, "already_closed", "Return all issued tools before billing.")
    days = sum((item.due - item.issued).days for item in loans)
    late = sum(max(0, (item.returned - item.due).days) for item in loans)
    rate = booking.rate
    if rate is None or rate <= 0 or rate != rate.quantize(PAISE):
        raise Problem(422, "invalid_rate", "Agree a tool hire rate before return.")
    for kind, quantity in (("tool_base", days), ("tool_late", late)):
        if quantity <= 0:
            continue
        amount = (Decimal(quantity) * rate).quantize(PAISE, rounding=ROUND_HALF_UP)
        if amount >= MAX_INR:
            raise Problem(422, "invalid_amount", "Tool hire exceeds the supported amount.")
        Charge.objects.create(request=booking, job=None, machine_id=loans[0].machine_id,
                              village_id=booking.farmer.village_id, kind=kind,
                              quantity=Decimal(quantity), rate=rate, amount=amount, unit="day")
