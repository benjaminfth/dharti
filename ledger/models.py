"""Ledger records for work charges, receipts, wages, adjustments, credit, reminders and commitments."""
from django.conf import settings
from django.db import models
from django.db.models import Q

from desk.models import Farmer, Notice, Record, Request, Village, foreign, quantity
from field.models import Job, Machine


def money():
    return models.DecimalField(max_digits=16, decimal_places=2)


CHARGE_KINDS = ("work", "tool_base", "tool_late", "tool_damage")
ADJUSTMENT_KINDS = (
    "credit_note",
    "debit_adjustment",
    "payment_reversal",
    "write_off",
    "write_off_reversal",
    "write_off_recovery",
)
ADJUSTMENT_STATES = ("pending", "approved", "reversed", "rejected")
REMINDER_STATUSES = ("pending", "submitted", "sent", "delivered", "failed", "skipped")
REMINDER_TYPES = ("invoice", "farmer", "bulk", "village")
REMINDER_SOURCES = ("manual", "automated")
TERM_TYPES = ("immediate", "deferred", "custom")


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
        indexes = [
            models.Index(fields=["village", "created_at"]),
            models.Index(fields=["kind", "created_at"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["request", "kind"], name="one_charge_per_request_kind"),
            models.CheckConstraint(condition=Q(kind__in=CHARGE_KINDS,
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


class Adjustment(Record):
    """Immutable authorized financial adjustment against a Charge (operational receivables record)."""

    reference = models.CharField(max_length=64, unique=True)
    charge = foreign(Charge)
    receipt = foreign(Receipt, null=True, blank=True)
    related_adjustment = foreign("self", null=True, blank=True)
    kind = models.CharField(max_length=24)
    amount = money()
    effective_date = models.DateField(db_index=True)
    reason = models.CharField(max_length=255)
    notes = models.TextField(blank=True, default="")
    state = models.CharField(max_length=16, default="approved")
    actor = foreign(settings.AUTH_USER_MODEL, related_name="ledger_adjustments")
    approved_by = foreign(settings.AUTH_USER_MODEL, null=True, blank=True,
                          related_name="approved_adjustments")
    approved_at = models.DateTimeField(null=True, blank=True)
    event_id = models.PositiveBigIntegerField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["charge", "kind", "state"]),
            models.Index(fields=["effective_date", "kind"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["receipt"],
                condition=Q(kind="payment_reversal", state="approved"),
                name="one_approved_reversal_per_receipt",
            ),
            models.CheckConstraint(
                condition=(
                    Q(amount__gt=0, kind__in=ADJUSTMENT_KINDS, state__in=ADJUSTMENT_STATES)
                    & (~Q(kind="payment_reversal") | Q(receipt__isnull=False))
                ),
                name="valid_adjustment",
            ),
        ]


class CreditTermHistory(Record):
    """Audit trail of payment due-date changes on a request."""

    request = foreign(Request)
    previous_due = models.DateField(null=True, blank=True)
    new_due = models.DateField(null=True, blank=True)
    term_type = models.CharField(max_length=16, default="custom")
    reason = models.CharField(max_length=255, default="")
    actor = foreign(settings.AUTH_USER_MODEL)
    event_id = models.PositiveBigIntegerField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["request", "created_at"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(term_type__in=TERM_TYPES),
                name="valid_credit_term_type",
            ),
        ]


class FarmerCreditLimit(Record):
    """Optional credit limit configured per farmer (never a payment or ledger transaction)."""

    farmer = models.OneToOneField(Farmer, on_delete=models.PROTECT)
    limit_amount = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    reason = models.CharField(max_length=255, default="")
    updated_by = foreign(settings.AUTH_USER_MODEL)
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(limit_amount__isnull=True) | Q(limit_amount__gte=0)) & Q(version__gt=0),
                name="valid_farmer_credit_limit",
            ),
        ]


class CreditLimitHistory(Record):
    """Immutable audit trail of farmer credit-limit modifications and overrides."""

    farmer = foreign(Farmer)
    previous_limit = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    new_limit = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    reason = models.CharField(max_length=255)
    override_note = models.CharField(max_length=255, blank=True, default="")
    actor = foreign(settings.AUTH_USER_MODEL)
    event_id = models.PositiveBigIntegerField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["farmer", "created_at"])]


class ReminderPolicy(Record):
    """Singleton configuration for automated WhatsApp payment reminders and default terms."""

    label = models.CharField(max_length=64, unique=True, default="default")
    enabled = models.BooleanField(default=False)
    default_payment_days = models.PositiveIntegerField(null=True, blank=True)
    days_before_due = models.PositiveIntegerField(default=3)
    remind_on_due = models.BooleanField(default=True)
    days_after_due = models.PositiveIntegerField(default=1)
    overdue_interval_days = models.PositiveIntegerField(default=7)
    min_interval_hours = models.PositiveIntegerField(default=24)
    max_attempts_per_invoice = models.PositiveIntegerField(default=5)
    eligible_statuses = models.JSONField(default=list)
    preferred_language = models.CharField(max_length=8, default="auto")
    updated_by = foreign(settings.AUTH_USER_MODEL, null=True, blank=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    id=1,
                    preferred_language__in=("auto", "en", "hi"),
                    overdue_interval_days__gt=0,
                    max_attempts_per_invoice__gt=0,
                    version__gt=0,
                ),
                name="single_reminder_policy",
            ),
        ]


class ReminderLog(Record):
    """Persistent payment reminder history linked to desk.Notice transport records."""

    farmer = foreign(Farmer)
    charge = foreign(Charge, null=True, blank=True)
    notice = foreign(Notice, null=True, blank=True)
    outstanding_amount = money()
    language = models.CharField(max_length=2, default="hi")
    template_ref = models.CharField(max_length=120, blank=True, default="")
    body = models.TextField()
    reminder_type = models.CharField(max_length=16, default="invoice")
    source = models.CharField(max_length=16, default="manual")
    policy_stage = models.CharField(max_length=32, blank=True, default="")
    initiating_user = foreign(settings.AUTH_USER_MODEL, null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    provider_ref = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=16, default="pending")
    failure_reason = models.CharField(max_length=255, blank=True, default="")
    retry_count = models.PositiveIntegerField(default=0)
    last_retry_at = models.DateTimeField(null=True, blank=True)
    idempotency_key = models.CharField(max_length=255, unique=True)

    class Meta:
        indexes = [
            models.Index(fields=["farmer", "created_at"]),
            models.Index(fields=["charge", "created_at"]),
            models.Index(fields=["status", "created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    status__in=REMINDER_STATUSES,
                    reminder_type__in=REMINDER_TYPES,
                    source__in=REMINDER_SOURCES,
                    language__in=("en", "hi"),
                    outstanding_amount__gte=0,
                ),
                name="valid_reminder_log",
            ),
        ]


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
