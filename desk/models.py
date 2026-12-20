from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Now


class Record(models.Model):
    created_at = models.DateTimeField(db_default=Now(), editable=False)

    class Meta:
        abstract = True


class Gate(Record):
    label = models.CharField(max_length=255, unique=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(id=1), name="single_gate")]


class Event(Record):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    token = models.UUIDField()
    digest = models.CharField(max_length=255)
    action = models.CharField(max_length=255)
    subject = models.CharField(max_length=255, db_index=True)
    result = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["actor", "token"], name="actor_replay_token")
        ]


SERVICES = ("tractor", "rotavator", "drill", "combine", "reaper", "tool")
EQUIPMENT_BEHAVIORS = SERVICES
NOTICE_STATES = (
    "pending", "sending", "queued", "sent", "delivered", "read", "failed",
    "uncertain", "suppressed",
)


def quantity(**kwargs):
    return models.DecimalField(max_digits=16, decimal_places=6, **kwargs)


def foreign(model, **kwargs):
    return models.ForeignKey(model, on_delete=models.PROTECT, **kwargs)


class Village(Record):
    version = models.PositiveIntegerField(default=1)
    district = models.CharField(max_length=255)
    name = models.CharField(max_length=255)
    factor = quantity(null=True)

    def __str__(self):
        return f"{self.name}, {self.district}"

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["district", "name"], name="district_village"),
            models.CheckConstraint(condition=Q(factor__gt=0), name="positive_village_factor"),
        ]


class Farmer(Record):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    language = models.CharField(max_length=2, default="en")
    address = models.CharField(max_length=255, blank=True)
    portal_source = models.CharField(max_length=16, blank=True)
    temporary_password = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=255, db_index=True)
    village = foreign(Village)

    class Meta:
        indexes = [models.Index(fields=["village", "name"])]


class Plot(Record):
    farmer = foreign(Farmer)
    village = foreign(Village)
    label = models.CharField(max_length=255)
    original = quantity()
    unit = models.CharField(max_length=255)
    factor = quantity()
    acres = quantity()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["farmer", "village", "label"], name="unique_plot"),
            models.CheckConstraint(condition=Q(original__gt=0, factor__gt=0, acres__gt=0),
                                   name="positive_area"),
            models.CheckConstraint(condition=Q(unit="acre", factor=1) | Q(unit="bigha"),
                                   name="plot_unit"),
        ]


class FarmerRegistration(Record):
    reference = models.UUIDField(unique=True)
    source_hash = models.CharField(max_length=64, blank=True)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=255)
    village = foreign(Village, null=True)
    requested_location = models.CharField(max_length=255, blank=True)
    language = models.CharField(max_length=2, default="en")
    address = models.CharField(max_length=255, blank=True)
    previous_customer = models.BooleanField(default=False)
    state = models.CharField(max_length=16, default="pending")
    version = models.PositiveIntegerField(default=1)
    reviewer = foreign(settings.AUTH_USER_MODEL, null=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True)
    reason = models.CharField(max_length=255, blank=True)
    farmer = foreign(Farmer, null=True)


class EquipmentType(Record):
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=80)
    behavior = models.CharField(max_length=16)
    position = models.PositiveIntegerField()
    active = models.BooleanField(default=True)
    bookable = models.BooleanField(default=True)
    requires_tractor = models.BooleanField(default=False)
    requires_operator = models.BooleanField(default=True)
    rate = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ("position", "code")
        constraints = [
            models.CheckConstraint(
                condition=Q(behavior__in=EQUIPMENT_BEHAVIORS, position__gt=0)
                & (Q(requires_tractor=False) | Q(behavior__in=("rotavator", "drill")))
                & (Q(rate__isnull=True) | Q(rate__gt=0)),
                name="equipment_type_rules",
            ),
        ]


class Resource(Record):
    version = models.PositiveIntegerField(default=1)
    code = models.CharField(max_length=255, unique=True)
    kind = models.CharField(max_length=255, db_index=True)
    equipment_type = foreign(EquipmentType, to_field="code", null=True)
    operator = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)

    @property
    def type_code(self):
        return None if self.kind == "operator" else self.equipment_type_id or self.kind

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(kind="operator", operator__isnull=False)
                | Q(kind__in=EQUIPMENT_BEHAVIORS, operator__isnull=True),
                name="valid_resource_operator",
            )
        ]


class BookingOrder(Record):
    """Parent multi-service booking order; child Requests keep independent operational lifecycles."""

    farmer = foreign(Farmer)
    phone = models.CharField(max_length=255)
    channel = models.CharField(max_length=32, default="portal")
    note = models.TextField(default="", blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    submitted_by = foreign(settings.AUTH_USER_MODEL, null=True, blank=True)
    event_id = models.PositiveBigIntegerField(null=True, blank=True)

    @property
    def order_ref(self):
        return f"ORD-{self.pk:06d}"


class Deal(Record):
    name = models.CharField(max_length=255)
    village = foreign(Village)
    service = models.CharField(max_length=255)
    rate = models.DecimalField(max_digits=16, decimal_places=2)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(rate__gt=0) & ~Q(service=""), name="deal_terms")
        ]


class Request(Record):
    order = foreign(BookingOrder, null=True, blank=True)
    requested_quantity = quantity(null=True, blank=True)
    estimated_amount = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    alternative_date = models.DateField(null=True, blank=True)
    prerequisite = foreign("self", null=True, blank=True, related_name="dependent_requests")
    booking_reference = models.UUIDField(null=True, blank=True, db_index=True)
    phone = models.CharField(max_length=255)
    channel = models.CharField(max_length=255)
    note = models.TextField(default="")
    farmer = foreign(Farmer, null=True)
    plot = foreign(Plot, null=True)
    crop = models.CharField(max_length=255, null=True)
    service = models.CharField(max_length=255, null=True)
    tool_type = models.CharField(max_length=255, null=True)
    desired = models.DateTimeField(null=True)
    latest = models.DateTimeField(null=True)
    duration = models.IntegerField(null=True)
    travel = models.IntegerField(null=True)
    deal = foreign(Deal, null=True)
    parent = models.OneToOneField("self", null=True, on_delete=models.PROTECT)
    rate = models.DecimalField(max_digits=16, decimal_places=2, null=True)
    state = models.CharField(max_length=255, default="lead")
    version = models.IntegerField(default=1)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                     on_delete=models.PROTECT, related_name="farmer_cancellations")
    cancellation_source = models.CharField(max_length=16, blank=True)
    cancellation_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        indexes = [models.Index(fields=["state", "created_at", "id"]),
                   models.Index(fields=["farmer", "state"])]
        constraints = [
            models.CheckConstraint(condition=Q(requested_quantity__isnull=True) | Q(requested_quantity__gt=0),
                                   name="request_positive_quantity"),
            models.CheckConstraint(condition=Q(estimated_amount__isnull=True) | Q(estimated_amount__gte=0),
                                   name="request_nonnegative_estimate"),
            models.CheckConstraint(
                condition=Q(channel__in=("call", "missed", "voice", "group", "portal"),
                            state__in=("lead", "queued", "reserved", "held", "running",
                                       "pending_confirmation", "out", "done", "cancelled"),
                            version__gt=0),
                name="request_state",
            ),
            models.CheckConstraint(
                condition=Q(duration__gt=0, travel__gte=0, rate__gt=0) & ~Q(service=""),
                name="request_values",
            ),
            models.CheckConstraint(
                condition=Q(desired__isnull=True, latest__isnull=True)
                | Q(desired__isnull=False, latest__isnull=False, latest__gt=models.F("desired")),
                name="request_window",
            ),
            models.CheckConstraint(
                condition=Q(parent__isnull=True) | Q(service__isnull=False, service="reaper"),
                name="reaper_parent",
            ),
            models.CheckConstraint(
                condition=Q(service="tool", service__isnull=False, tool_type__isnull=False,
                            tool_type__in=("SPR", "PMP"))
                | (~Q(service="tool") & Q(tool_type__isnull=True)),
                name="matching_tool_type",
            ),
            models.CheckConstraint(
                condition=Q(state__in=("lead", "cancelled"))
                | (Q(farmer__isnull=False, desired__isnull=False, service__isnull=False,
                     duration__isnull=False, travel__isnull=False)
                   & (Q(service="tool") | Q(plot__isnull=False, crop__isnull=False))
                   & (Q(rate__isnull=False) | Q(state="queued", parent__isnull=False))),
                name="complete_intake",
            ),
        ]


class Slot(Record):
    resource = foreign(Resource)
    request = foreign(Request, null=True)
    start = models.DateTimeField()
    end = models.DateTimeField()
    reason = models.CharField(max_length=255)
    released = models.DateTimeField(null=True)

    class Meta:
        indexes = [models.Index(fields=["resource", "start", "end"])]
        constraints = [
            models.CheckConstraint(condition=Q(end__gt=models.F("start")), name="slot_interval"),
            models.CheckConstraint(
                condition=Q(request__isnull=True, reason="leave")
                | Q(request__isnull=False, reason="booking"), name="slot_reason",
            ),
        ]


class FarmerIssue(Record):
    farmer = foreign(Farmer)
    request = foreign("Request", null=True)
    kind = models.CharField(max_length=24)
    detail = models.CharField(max_length=255)
    resolved = models.DateTimeField(null=True)
    response = models.CharField(max_length=255, blank=True)


class Notice(Record):
    request = foreign(Request, null=True)
    recipient = models.CharField(max_length=255)
    body = models.TextField()
    kind = models.CharField(max_length=255)
    key = models.CharField(max_length=255, unique=True)
    sent = models.DateTimeField(null=True)
    sender = foreign(settings.AUTH_USER_MODEL, null=True)
    sid = models.CharField(max_length=255, null=True, unique=True)
    state = models.CharField(max_length=255, default="pending")

    class Meta:
        indexes = [models.Index(fields=["sent", "kind"])]
        constraints = [
            models.CheckConstraint(condition=Q(state__in=NOTICE_STATES), name="notice_state"),
        ]


class WhatsAppEvent(models.Model):
    account = models.CharField(max_length=32)
    message_id = models.CharField(max_length=512)
    kind = models.CharField(max_length=64)
    payload = models.JSONField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = (("account", "message_id", "kind"),)


class WhatsAppConversation(Record):
    account = models.CharField(max_length=32)
    phone = models.CharField(max_length=20, db_index=True)
    session = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=1)
    processing_token = models.UUIDField(null=True, blank=True)
    processing_started_at = models.DateTimeField(null=True, blank=True)
    last_message_id = models.CharField(max_length=512, blank=True)
    last_reply = models.TextField(blank=True)
    last_error = models.CharField(max_length=64, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["account", "phone"], name="unique_wa_conversation"),
        ]


class WhatsAppProcessedMessage(Record):
    account = models.CharField(max_length=32)
    message_id = models.CharField(max_length=512)
    phone = models.CharField(max_length=20, db_index=True)
    status = models.CharField(max_length=32, default="claimed")
    reply = models.TextField(blank=True)
    error = models.CharField(max_length=64, blank=True)
    notice = foreign(Notice, null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["account", "message_id"], name="unique_wa_processed_msg"),
        ]

class Employee(Record):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    code = models.CharField(max_length=32, unique=True)
    phone = models.CharField(max_length=13, blank=True)
    setup_hash = models.CharField(max_length=128, blank=True)
    temporary = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)
    session_generation = models.PositiveIntegerField(default=0)


class Business(Record):
    name = models.CharField(max_length=150, default="Dharti Agri Rentals")
    phone = models.CharField(max_length=13, blank=True)
    version = models.PositiveIntegerField(default=1)
    tractor = models.DecimalField(max_digits=16, decimal_places=2, default="800.00")
    rotavator = models.DecimalField(max_digits=16, decimal_places=2, default="1000.00")
    drill = models.DecimalField(max_digits=16, decimal_places=2, default="900.00")
    combine = models.DecimalField(max_digits=16, decimal_places=2, default="2000.00")
    tool = models.DecimalField(max_digits=16, decimal_places=2, default="300.00")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1, tractor__gt=0, rotavator__gt=0, drill__gt=0,
                                               combine__gt=0, tool__gt=0), name="single_business_rates")
        ]


CUSTODY_STATES = ("dispatched", "in_use", "returned")


class EquipmentCustody(Record):
    """Tracks physical dispatch and return of non-tool equipment from the facility."""
    resource = foreign(Resource)
    request = foreign(Request)
    operator = foreign(settings.AUTH_USER_MODEL, null=True, blank=True)
    status = models.CharField(max_length=16, default="dispatched")
    dispatched_at = models.DateTimeField()
    expected_return_at = models.DateTimeField()
    returned_at = models.DateTimeField(null=True, blank=True)
    dispatch_note = models.CharField(max_length=255, blank=True)
    return_note = models.CharField(max_length=255, blank=True)
    dispatched_by = foreign(settings.AUTH_USER_MODEL, related_name="+")
    returned_by = foreign(settings.AUTH_USER_MODEL, null=True, blank=True, related_name="+")
    version = models.PositiveIntegerField(default=1)

    class Meta:
        indexes = [
            models.Index(fields=["resource", "returned_at"]),
            models.Index(fields=["request", "resource"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["resource"],
                condition=Q(returned_at__isnull=True),
                name="one_open_equipment_custody",
            ),
            models.UniqueConstraint(
                fields=["request", "resource"],
                name="unique_request_resource_custody",
            ),
            models.CheckConstraint(
                condition=Q(status__in=CUSTODY_STATES, version__gt=0),
                name="valid_custody_status",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="returned", returned_at__isnull=False, returned_by__isnull=False)
                    | Q(status__in=("dispatched", "in_use"),
                        returned_at__isnull=True, returned_by__isnull=True)
                ),
                name="consistent_equipment_custody",
            ),
        ]


COMPLETION_STATES = ("pending_confirmation", "confirmed")


class CompletionConfirmation(Record):
    """Two-step work completion record linking operator submission to final confirmation."""
    request = models.OneToOneField(Request, on_delete=models.PROTECT)
    job_id = models.PositiveIntegerField(unique=True)
    image_ref = models.CharField(max_length=255)
    final_meter = quantity()
    idle_hours = quantity(default=0)
    acres = quantity()
    submitted_by = foreign(settings.AUTH_USER_MODEL, related_name="+")
    submitted_at = models.DateTimeField()
    status = models.CharField(max_length=24, default="pending_confirmation")
    confirmed_by = foreign(settings.AUTH_USER_MODEL, null=True, blank=True, related_name="+")
    confirmed_role = models.CharField(max_length=16, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    notice = foreign(Notice, null=True, blank=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        indexes = [
            models.Index(fields=["status", "submitted_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=COMPLETION_STATES, version__gt=0),
                name="valid_completion_status",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="confirmed", confirmed_by__isnull=False,
                      confirmed_at__isnull=False)
                    & ~Q(confirmed_role="")
                ) | Q(status="pending_confirmation", confirmed_by__isnull=True,
                      confirmed_at__isnull=True, confirmed_role=""),
                name="consistent_completion_confirmation",
            ),
        ]
