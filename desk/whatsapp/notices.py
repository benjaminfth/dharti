"""Role-checked HTTP adapters. Only A07 can read, claim or persist a notice."""
from importlib import import_module
from uuid import UUID, uuid4

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from shared.errors import Problem
from shared.permissions import require_role
from .delivery import Dispatch, Sandbox, SID

NOTICE_STATES = {"pending", "sending", "queued", "sent", "delivered", "read",
                 "failed", "uncertain", "suppressed"}


def services():
    try:
        return import_module("desk.notices")
    except ModuleNotFoundError as exc:
        if exc.name != "desk.notices":
            raise
        raise Problem(500, "notices_unavailable", "Desk notice services are not connected.") from None


def validate_command(request, notice_id):
    require_role(request.user, "DO")
    if notice_id < 1 or notice_id > 2**63 - 1 or request.GET or request.body:
        raise Problem(400, "malformed", "Use only a notice ID.")
    try:
        return UUID(request.headers.get("Idempotency-Key", ""))
    except ValueError:
        raise Problem(400, "malformed", "A valid Idempotency-Key is required.") from None


def acknowledgement(result, notice_id):
    if (not isinstance(result, dict) or result.get("id") != notice_id
            or type(result.get("event")) is not int or result["event"] < 1
            or result.get("status") not in NOTICE_STATES):
        raise Problem(500, "unknown_result", "Reconcile this notice with dispatch before retrying.")
    return JsonResponse({key: result[key] for key in ("id", "event", "status")})


@require_POST
@csrf_protect
def send(request, notice_id):
    token = validate_command(request, notice_id)
    desk = services()
    from desk.messaging import configured, deliver
    if configured():
        return acknowledgement(deliver(request.user, token, notice_id), notice_id)
    sandbox = Sandbox()  # Validate local configuration before claiming. No network.
    claim = desk.claim_notice(request.user, token, notice_id)
    if isinstance(claim, dict) and "recipient" in claim:
        from desk.messaging import window
        allowed, recent = window(claim["recipient"])
        claim = Dispatch(notice_id, claim["recipient"], claim["body"], allowed,
                         allowed, allowed, not allowed, True, recent)
    if not isinstance(claim, Dispatch):
        return acknowledgement(claim, notice_id)
    state, sid = sandbox.send(notice_id, claim)
    if state == "suppressed":
        state = "failed"
    # Never retry the provider if persistence fails. The durable claim holds the notice.
    result = desk.record_result(request.user, uuid4(), notice_id, state, sid)
    return acknowledgement(result, notice_id)


@require_POST
@csrf_protect
def refresh(request, notice_id):
    token = validate_command(request, notice_id)
    desk = services()
    notice = desk.read_notice(request.user, notice_id)
    sid = notice.get("sid")
    if sid and sid.startswith("wamid."):
        from desk.inbox import reconcile
        reconcile(sid)
        return JsonResponse({"id": notice_id, "status": desk.read_notice(request.user, notice_id)["state"]})
    if (notice.get("id") != notice_id or not isinstance(sid, str) or not SID.fullmatch(sid)
            or notice.get("state") not in {"queued", "sent", "delivered", "uncertain"}):
        raise Problem(409, "review_required", "No refreshable message. Check with dispatch.")
    state = Sandbox().fetch(sid)
    # A07 checks the SID again under the gate and rejects stale transitions.
    result = desk.record_result(request.user, token, notice_id, state, sid)
    return acknowledgement(result, notice_id)
