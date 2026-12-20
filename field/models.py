from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import F, Q

from desk.models import Record, Request, Resource, foreign, quantity


POWERED_KINDS = ("tractor", "combine", "reaper")


class Machine(Record):
    resource = models.OneToOneField(Resource, on_delete=models.PROTECT)
    meter = quantity(default=0)
    due = quantity(null=True)
    interval = quantity(null=True)
    approaching_threshold = quantity(default=Decimal("10"))
    last_service_meter = quantity(null=True, blank=True)
    last_service_at = models.DateTimeField(null=True, blank=True)
    last_meter_at = models.DateTimeField(null=True, blank=True)
    down = models.BooleanField(default=False)

    @property
    def is_powered(self):
        return self.resource.kind in POWERED_KINDS

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(meter__gte=0, due__gte=0, interval__gt=0),
                name="machine_readings",
            ),
        ]


class Job(Record):
    request = foreign(Request)
    operator = foreign(settings.AUTH_USER_MODEL)
    machine = foreign(Machine)
    attachment = foreign(Resource, null=True)
    start = models.DateTimeField()
    initial = quantity()
    end = models.DateTimeField(null=True)
    final = quantity(null=True)
    idle = quantity(default=0)
    acres = quantity(null=True)
    photo = models.BinaryField(null=True)
    assent = models.DateTimeField(null=True)
    state = models.CharField(max_length=16, default="running")

    class Meta:
        indexes = [models.Index(fields=["request", "state"])]
        constraints = [
            models.UniqueConstraint(
                fields=["request"], condition=Q(state__in=["running", "signed"]),
                name="one_live_or_signed_visit",
            ),
            models.UniqueConstraint(
                fields=["operator"], condition=Q(state="running"), name="operator_running_once",
            ),
            models.UniqueConstraint(
                fields=["machine"], condition=Q(state="running"), name="machine_running_once",
            ),
            models.CheckConstraint(
                condition=Q(initial__gte=0, idle__gte=0, acres__gt=0),
                name="valid_visit_quantities",
            ),
            models.CheckConstraint(
                condition=(
                    Q(state="running", end__isnull=True, final__isnull=True, idle=0,
                      acres__isnull=True, assent__isnull=True, photo__isnull=True)
                    | (Q(end__isnull=False, end__gte=F("start"), final__isnull=False)
                       & (Q(state="signed", final__gt=F("initial") + F("idle"),
                            acres__isnull=False, assent__isnull=False, photo__isnull=False)
                          | Q(state="interrupted", final__gte=F("initial") + F("idle"),
                              assent__isnull=True)))
                ),
                name="consistent_visit_state",
            ),
        ]


class Fill(Record):
    job = foreign(Job, null=True, blank=True)
    machine = foreign(Machine)
    recorded_by = foreign(settings.AUTH_USER_MODEL, null=True, blank=True)
    litres = quantity()
    cost = models.DecimalField(max_digits=16, decimal_places=2)
    unit_price = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    fueled_at = models.DateTimeField(null=True, blank=True)
    meter_reading = quantity(null=True, blank=True)
    note = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        indexes = [models.Index(fields=["machine", "created_at"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(litres__gt=0, cost__gte=0), name="valid_fuel_fill",
            ),
        ]


class Loan(Record):
    request = models.OneToOneField(Request, on_delete=models.PROTECT)
    machine = foreign(Machine)
    issued = models.DateField()
    due = models.DateField()
    out_condition = models.CharField(max_length=255)
    deposit = models.DecimalField(max_digits=16, decimal_places=2, default=1000)
    returned = models.DateField(null=True)
    in_condition = models.CharField(max_length=255, null=True)
    damage = models.DecimalField(max_digits=16, decimal_places=2, null=True)
    refund = models.DecimalField(max_digits=16, decimal_places=2, null=True)

    class Meta:
        indexes = [models.Index(fields=["due"], condition=Q(returned__isnull=True),
                                name="open_loan_due")]
        constraints = [
            models.UniqueConstraint(fields=["machine"], condition=Q(returned__isnull=True),
                                    name="one_open_tool_holder"),
            models.CheckConstraint(condition=Q(due__gt=F("issued"), deposit=1000),
                                   name="valid_tool_issue"),
            models.CheckConstraint(
                condition=(
                    Q(returned__isnull=True, in_condition__isnull=True,
                      damage__isnull=True, refund__isnull=True)
                    | Q(returned__isnull=False, returned__gte=F("issued"),
                        in_condition__isnull=False, damage__isnull=False, damage__gte=0,
                        refund__isnull=False, refund__gte=0, refund=F("deposit") - F("damage"))
                ), name="consistent_tool_return",
            ),
        ]

    def late_days(self, today):
        return max(0, ((self.returned or today) - self.due).days)
class Fault(Record):
    machine = foreign(Machine)
    job = foreign(Job, null=True)
    detail = models.CharField(max_length=255)
    fixed = models.DateTimeField(null=True)
    mechanic = foreign(settings.AUTH_USER_MODEL, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["machine"], condition=Q(fixed__isnull=True),
                                    name="one_open_machine_fault"),
            models.CheckConstraint(
                condition=Q(fixed__isnull=True, mechanic__isnull=True)
                | Q(fixed__isnull=False, mechanic__isnull=False),
                name="fault_repair_details",
            ),
        ]


class Service(Record):
    machine = foreign(Machine)
    reading = quantity()
    cost = models.DecimalField(max_digits=16, decimal_places=2)
    mechanic = foreign(settings.AUTH_USER_MODEL)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(reading__gte=0, cost__gte=0),
                                   name="valid_service_record"),
        ]


class Part(Record):
    sku = models.CharField(max_length=255, unique=True)
    label = models.CharField(max_length=255)
    description = models.CharField(max_length=255, blank=True, default="")
    category = models.CharField(max_length=64, blank=True, default="")
    compatible_types = models.CharField(max_length=255, blank=True, default="")
    unit = models.CharField(max_length=24, default="unit")
    unit_cost = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    minimum = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)


class Movement(Record):
    part = foreign(Part)
    delta = models.IntegerField()
    kind = models.CharField(max_length=16, default="adjustment")
    unit_cost = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    reason = models.CharField(max_length=255)
    service = foreign(Service, null=True, blank=True)
    fault = foreign(Fault, null=True, blank=True)
    recorded_by = foreign(settings.AUTH_USER_MODEL, null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(delta__lt=0) | Q(delta__gt=0, service__isnull=True),
                                   name="signed_part_movement"),
        ]


class MeterLog(Record):
    machine = foreign(Machine)
    job = foreign(Job, null=True, blank=True)
    service = foreign(Service, null=True, blank=True)
    actor = foreign(settings.AUTH_USER_MODEL, null=True, blank=True)
    source = models.CharField(max_length=16, default="job")
    previous_reading = quantity()
    new_reading = quantity()
    delta = quantity()
    reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        indexes = [models.Index(fields=["machine", "created_at"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(previous_reading__gte=0, new_reading__gte=0),
                name="valid_meter_log_readings",
            ),
        ]


MAINTENANCE_ORDER_STATES = ("scheduled", "in_progress", "completed", "cancelled")


class MaintenanceOrder(Record):
    machine = foreign(Machine)
    assigned_to = foreign(settings.AUTH_USER_MODEL, null=True, blank=True, related_name="+")
    created_by = foreign(settings.AUTH_USER_MODEL, null=True, blank=True, related_name="+")
    title = models.CharField(max_length=150)
    description = models.CharField(max_length=255, blank=True, default="")
    scheduled_start = models.DateTimeField()
    scheduled_end = models.DateTimeField()
    status = models.CharField(max_length=16, default="scheduled")
    completion_meter = quantity(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    service = foreign(Service, null=True, blank=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        indexes = [models.Index(fields=["machine", "status", "scheduled_start"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(scheduled_end__gt=F("scheduled_start"))
                & Q(status__in=MAINTENANCE_ORDER_STATES, version__gt=0),
                name="valid_maintenance_order",
            ),
        ]


ALERT_KINDS = ("approaching", "due", "overdue", "scheduled", "breakdown")
ALERT_SEVERITIES = ("info", "warning", "critical")


class MaintenanceAlert(Record):
    machine = foreign(Machine)
    kind = models.CharField(max_length=16)
    severity = models.CharField(max_length=16, default="warning")
    title = models.CharField(max_length=150)
    detail = models.CharField(max_length=255, blank=True, default="")
    current_meter = quantity(null=True, blank=True)
    threshold_meter = quantity(null=True, blank=True)
    unique_key = models.CharField(max_length=128, unique=True)
    active = models.BooleanField(default=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["active", "severity"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=ALERT_KINDS, severity__in=ALERT_SEVERITIES),
                name="valid_maintenance_alert",
            ),
        ]


class RepairExpense(Record):
    machine = foreign(Machine)
    service = models.OneToOneField(Service, null=True, blank=True, on_delete=models.PROTECT)
    fault = foreign(Fault, null=True, blank=True)
    description = models.CharField(max_length=255)
    parts_cost = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    labour_cost = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    external_cost = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    other_cost = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    total_cost = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    expense_date = models.DateField()
    recorded_by = foreign(settings.AUTH_USER_MODEL, null=True, blank=True)
    receipt_ref = models.CharField(max_length=128, blank=True, default="")
    note = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        indexes = [models.Index(fields=["machine", "expense_date"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    parts_cost__gte=0,
                    labour_cost__gte=0,
                    external_cost__gte=0,
                    other_cost__gte=0,
                    total_cost=F("parts_cost") + F("labour_cost") + F("external_cost") + F("other_cost"),
                ),
                name="valid_repair_expense",
            ),
        ]
