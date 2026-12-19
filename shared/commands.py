"""Transaction boundary for local business commands. Never call providers here."""
import json
from hashlib import sha256
from uuid import UUID

from django.db import transaction

from desk.models import Event, Gate
from .errors import Problem
from .permissions import active_actor, require_role


def lock_gate():
    try:
        Gate.objects.select_for_update().get(pk=1)
    except Gate.DoesNotExist:
        raise Problem(500, "gate_missing", "Service unavailable.") from None


def check_version(record, version):
    if type(version) is not int or version < 1:
        raise Problem(400, "malformed", "A positive version is required.")
    if record.version != version:
        raise Problem(409, "stale_version", "Refresh the record.")


def execute(*, actor_id, roles, token, action, subject, payload, scope, apply):
    """Use validated JSON primitives, including a hash for any uploaded file.

    scope(actor) must filter by current access, independent of mutable workflow
    state. Return None for a hidden target. apply(actor, target) checks versions
    and business state on fresh commands and returns (positive id, status).
    Only pass non-sensitive action names and typed record IDs as subject.
    """
    try:
        key = UUID(str(token))
    except ValueError:
        raise Problem(400, "malformed", "A valid Idempotency-Key is required.") from None
    canonical = json.dumps([action, subject, payload], sort_keys=True, separators=(",", ":"),
                           allow_nan=False)
    digest = sha256(canonical.encode()).hexdigest()
    with transaction.atomic(durable=True):
        lock_gate()
        actor = active_actor(actor_id)
        require_role(actor, roles)
        target = scope(actor)
        if target is None:
            raise Problem(404, "not_found", "Record unavailable.")
        prior = Event.objects.filter(actor=actor, token=key).first()
        if prior:
            if prior.digest != digest:
                raise Problem(409, "duplicate_reference", "Use a new key for changed input.")
            return {**prior.result, "event": prior.pk}
        record_id, status = apply(actor, target)
        if type(record_id) is not int or record_id < 1 or not isinstance(status, str) or not 0 < len(status) <= 255:
            raise ValueError("Invalid command acknowledgement")
        result = {"id": record_id, "status": status}
        event = Event.objects.create(actor=actor, token=key, action=action, subject=subject,
                                     digest=digest, result=result)
        return {**result, "event": event.pk}
