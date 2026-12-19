"""Daily receivables and owner-managed equipment commitments."""
import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import DateField, F, Sum
from django.db.models.functions import Coalesce, TruncDate
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from desk.models import Notice, Request
from desk.notices import enqueue_reminder
from field.models import Machine
from shared.commands import execute
from shared.errors import Problem
from shared.permissions import require_role

from .models import Charge, Commitment
from .receivables import ZERO, balances

TRANSITIONS = {"due": "paid", "draft": "submitted", "submitted": "received"}


def due_lines(day):
    return balances(Charge.objects.all()).annotate(
        due_day=Coalesce("request__credit__due", TruncDate("created_at"),
                         output_field=DateField()),
    ).filter(due__gt=ZERO, due_day__lte=day)


def reminder_balance(request_id, day):
    return due_lines(day).filter(request_id=request_id).aggregate(total=Sum("due"))["total"] or ZERO


def reminder_rows(day):
    rows = due_lines(day).values("request_id", name=F("request__farmer__name")).annotate(
        total=Sum("due")).order_by("request_id")
    queued = set(Notice.objects.filter(kind="reminder", key__endswith=f":{day.isoformat()}")
                 .values_list("request_id", flat=True))
    return [{"id": r["request_id"], "farmer": r["name"], "amount": format(r["total"], ".2f"),
             "queued": r["request_id"] in queued} for r in rows]


def commitment_context():
    return {
        "machines": list(Machine.objects.order_by("resource__code").values("id", code=F("resource__code"))),
        "items": list(Commitment.objects.order_by("due", "pk").values(
            "id", "kind", "basis", "amount", "due", "state", "ref", code=F("machine__resource__code"))),
    }


def reject(message, status=422, code="invalid_commitment"):
    raise Problem(status, code, message)


@require_POST
@csrf_protect
def remind(request, id):
    require_role(request.user, "DO")
    if request.body:
        from field.views import json_body
        if json_body(request) != {}:
            reject("No reminder fields are accepted.", 400, "malformed")

    def apply(actor, booking):
        day = timezone.localdate()
        amount = reminder_balance(booking.pk, day)
        if not amount:
            reject("This request has no due balance.", 409, "already_closed")
        if not re.fullmatch(r"\+91[0-9]{10}", booking.phone):
            reject("This request has no valid contact.")
        body = f"\u0928\u092e\u0938\u094d\u0924\u0947, \u0905\u0928\u0941\u0930\u094b\u0927 #{booking.pk} \u0915\u0947 \u0932\u093f\u090f \u092c\u0915\u093e\u092f\u093e \u0930\u093e\u0936\u093f \u20b9{amount:.2f} \u0939\u0948\u0964"
        notice, created = enqueue_reminder(booking, day, body)
        return notice.pk, "queued" if created else "already_queued"

    return JsonResponse(execute(
        actor_id=request.user.pk, roles="DO", token=request.headers.get("Idempotency-Key"),
        action="remind", subject=f"request:{id}", payload={},
        scope=lambda _: Request.objects.filter(pk=id).first() if 0 < id < 2**63 else None,
        apply=apply,
    ))


@require_POST
@csrf_protect
def commitment(request, id=None):
    from field.views import json_body

    require_role(request.user, "O")
    data = json_body(request)
    required = {"state"} if id is not None else {"machine", "kind", "basis", "due", "ref"}
    if not isinstance(data, dict) or set(data) != required:
        reject("Check the submitted fields.", 400, "malformed")

    def apply(actor, row):
        if id is not None:
            if TRANSITIONS.get(row.state) != data["state"] or row.state not in TRANSITIONS:
                reject("This transition is unavailable.", 409, "already_closed")
            row.state = data["state"]
            row.save(update_fields=["state"])
            return row.pk, row.state
        raw = data["basis"]
        kind = data["kind"]
        if kind not in ("emi", "subsidy") or not isinstance(raw, str) or not re.fullmatch(
                r"[0-9]{1,14}\.[0-9]{2}", raw) or Decimal(raw) <= ZERO:
            reject("Enter a valid kind and positive basis.")
        try:
            day = date.fromisoformat(data["due"])
            if day.isoformat() != data["due"] or not 2 <= day.year <= 9998:
                raise ValueError
        except (TypeError, ValueError):
            reject("Enter a valid due date.")
        ref = data["ref"]
        if not isinstance(ref, str) or not ref.isprintable() or not 1 <= len(ref.strip()) <= 255:
            reject("Enter a valid reference.")
        ref = ref.strip()
        machine = data["machine"]
        if type(machine) is not int or not 0 < machine < 2**63 or not Machine.objects.filter(pk=machine).exists():
            reject("Machine unavailable.", 404, "not_found")
        if Commitment.objects.filter(ref__iexact=ref).exists():
            reject("Reference already recorded.", 409, "duplicate_reference")
        basis = Decimal(raw)
        amount = basis if kind == "emi" else (basis * Decimal("0.40")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP)
        row = Commitment.objects.create(machine_id=machine, kind=kind, basis=basis, amount=amount,
                                        due=day, ref=ref, state="due" if kind == "emi" else "draft")
        return row.pk, row.state

    return JsonResponse(execute(
        actor_id=request.user.pk, roles="O", token=request.headers.get("Idempotency-Key"),
        action="advance_commitment" if id is not None else "create_commitment",
        subject=f"commitment:{id}" if id is not None else "commitments", payload=data,
        scope=lambda _: True if id is None else (
            Commitment.objects.filter(pk=id).first() if 0 < id < 2**63 else None),
        apply=apply,
    ))
