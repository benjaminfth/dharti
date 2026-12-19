"""Ledger records for work charges, receipts, wages and checkout attempts."""
from django.conf import settings
from django.db import models
from django.db.models import Q

from desk.models import Record, Request, Village, foreign, quantity
from field.models import Job, Machine


def money():
    return models.DecimalField(max_digits=16, decimal_places=2)


class Charge(Record):
    request = foreign(Request, null=True)
    job = models.OneToOneField(Job, null=True, on_delete=models.PROTECT)
    machine = foreign(Machine, null=True)
    village = foreign(Village, null=True)
    kind = models.CharField(max_length=16, default="work")
    quantity = quantity()
    rate = money()
    amount = money()
    unit = models.CharField(max_length=8, default="hour")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["request", "kind"], name="one_charge_per_request_kind"),
            models.CheckConstraint(condition=Q(kind__in=["work", "tool_base", "tool_late"],
                                               quantity__gt=0, rate__gt=0, amount__gte=0),
                                   name="valid_work_charge"),
        ]


class Receipt(Record):
    charge = foreign(Charge)
    actor = foreign(settings.AUTH_USER_MODEL)
    method = models.CharField(max_length=16)
    amount = money()
    reference = models.CharField(max_length=255, null=True, unique=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0) & (
                    Q(method="cash") |
                    (Q(method__in=["upi", "razorpay_test"], reference__isnull=False)
                     & ~Q(reference=""))
                ),
                name="valid_receipt",
            ),
        ]


class Wage(Record):
    job = models.OneToOneField(Job, on_delete=models.PROTECT)
    hours = quantity()
    rate = money()
    amount = money()
    paid = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(hours__gte=0, rate__gt=0, amount__gte=0),
                                   name="valid_wage"),
        ]


BLOCKING_ATTEMPT_STATES = ("creating", "ready", "review")


class Attempt(Record):
    charge = foreign(Charge)
    actor = foreign(settings.AUTH_USER_MODEL)
    amount = money()
    order_id = models.CharField(max_length=255, null=True, unique=True)
    payment_id = models.CharField(max_length=255, null=True, unique=True)
    state = models.CharField(max_length=16, default="creating")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["charge"], condition=Q(state__in=BLOCKING_ATTEMPT_STATES),
                name="one_blocking_attempt_per_charge",
            ),
            models.CheckConstraint(
                condition=Q(amount__gt=0) & (
                    Q(state__in=["creating", "review", "failed"], payment_id__isnull=True)
                    | Q(state="ready", order_id__isnull=False, payment_id__isnull=True)
                    | Q(state="posted", order_id__isnull=False, payment_id__isnull=False)
                ),
                name="valid_checkout_attempt",
            ),
        ]


class Credit(Record):
    request = models.OneToOneField(Request, on_delete=models.PROTECT)
    due = models.DateField(db_index=True)
    note = models.CharField(max_length=255, default="")


class Commitment(Record):
    machine = models.ForeignKey(Machine, on_delete=models.PROTECT)
    kind = models.CharField(max_length=8)
    basis = models.DecimalField(max_digits=16, decimal_places=2)
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    due = models.DateField()
    state = models.CharField(max_length=12)
    ref = models.CharField(max_length=255, unique=True)

    class Meta:
        indexes = [models.Index(fields=["kind", "state", "due"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(basis__gt=0, amount__gte=0) & (
                    Q(kind="emi", state__in=["due", "paid"])
                    | Q(kind="subsidy", state__in=["draft", "submitted", "received"])
                ), name="valid_commitment"
            )
        ]
