"""Persist the charge and wage from signed measurements under the write gate."""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction

from ledger.models import Charge, Wage
from ledger.pricing import MAX_INR, PAISE, work_quote
from shared.errors import Problem


def post_work(visit):
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Post work inside the visit completion transaction.")
    booking = visit.request
    if visit.state != "signed" or booking.state != "done":
        raise Problem(409, "already_closed", "Only signed and completed work can be posted.")
    terms = work_quote(initial=visit.initial, final=visit.final, idle=visit.idle,
                       acres=visit.acres, service=booking.service, rate=booking.rate)
    hours = visit.final - visit.initial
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

    Charge.objects.create(
        request=booking, job=visit, machine_id=visit.machine_id, village_id=booking.plot.village_id,
        quantity=Decimal(terms["quantity"]), rate=Decimal(terms["rate"]), amount=Decimal(terms["amount"]),
    )
    Wage.objects.create(job=visit, hours=hours, rate=wage_rate, amount=wage_amount)
