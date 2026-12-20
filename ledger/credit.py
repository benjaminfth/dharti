from datetime import date
from django.db.models import Sum
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from desk.models import Request
from field.views import json_body
from shared.commands import execute
from shared.errors import Problem
from shared.permissions import require_role
from .models import Charge, Credit, CreditTermHistory, TERM_TYPES
from .receivables import ZERO, balances


def set_terms(*, actor_id, request_id, token, payload):
    if (not isinstance(payload, dict) or "due" not in payload
            or payload.keys() - {"due", "note", "term_type", "reason"}):
        raise Problem(400, "malformed", "Supply a due date and optional note.")
    try:
        due = date.fromisoformat(payload["due"])
        if due.isoformat() != payload["due"] or not 2 <= due.year <= 9998:
            raise ValueError
    except (ValueError, TypeError):
        raise Problem(422, "invalid_due", "Enter a valid due date.") from None
    note = payload.get("note", "")
    if not isinstance(note, str) or len(note) > 255 or (note and not note.isprintable()):
        raise Problem(422, "invalid_note", "Enter a note up to 255 characters.")
    term_type = payload.get("term_type", "custom")
    if term_type not in TERM_TYPES:
        raise Problem(422, "invalid_term_type", "Choose immediate, deferred or custom terms.")
    reason = payload.get("reason", note)
    if not isinstance(reason, str) or len(reason) > 255 or (reason and not reason.isprintable()):
        raise Problem(422, "invalid_reason", "Enter a reason up to 255 characters.")

    def apply(actor, booking):
        if not balances(Charge.objects.filter(request=booking)).filter(due__gt=ZERO).exists():
            raise Problem(409, "already_closed", "This request has no outstanding charges.")
        prior = Credit.objects.filter(request=booking).first()
        previous_due = prior.due if prior else None
        Credit.objects.update_or_create(request=booking, defaults={"due": due, "note": note.strip()})
        if previous_due != due or not prior:
            CreditTermHistory.objects.create(
                request=booking,
                previous_due=previous_due,
                new_due=due,
                term_type=term_type,
                reason=(reason or note or "Payment terms updated").strip()[:255],
                actor=actor,
            )
        return booking.pk, "terms_updated"

    return execute(actor_id=actor_id, roles="DO", token=token, action="credit_terms",
                   subject=f"request:{request_id}", payload=payload,
                   scope=lambda _: Request.objects.filter(pk=request_id).first(), apply=apply)


def village_exposure():
    return [{"village": row["village_id"], "name": row["village__name"], "due": f'{row["total"]:.2f}'}
            for row in balances(Charge.objects.all()).values("village_id", "village__name")
            .annotate(total=Sum("due")).order_by("village__name", "village_id")]


@require_POST
@csrf_protect
def terms_view(request, id):
    require_role(request.user, "DO")
    return JsonResponse(set_terms(actor_id=request.user.pk, request_id=id,
                                  token=request.headers.get("Idempotency-Key"),
                                  payload=json_body(request)))
