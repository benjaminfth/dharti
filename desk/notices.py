"""Server-only notice handoff. No provider calls or browser delivery data."""
import re

from django.db import connection
from django.utils import timezone

from shared.commands import execute
from shared.errors import Problem
from shared.permissions import active_actor, require_role
from .models import EquipmentType, Notice

def enqueue_reminder(row, day, body):
    if not connection.in_atomic_block:
        raise RuntimeError("Enqueue inside the reminder command")
    return Notice.objects.get_or_create(
        key=f"reminder:{row.pk}:{day.isoformat()}",
        defaults={"request": row, "recipient": row.phone, "kind": "reminder", "body": body},
    )


def enqueue_order_ack(order, lines):
    """Queue one consolidated order acknowledgement in the farmer's preferred language."""
    if not connection.in_atomic_block:
        raise RuntimeError("Enqueue inside the order command")
    farmer = order.farmer
    count = len(lines)
    refs = ", ".join(f"#{r.pk}" for r in lines)
    if farmer.language == "hi":
        body = (
            f"नमस्ते {farmer.name} जी, धरती एग्री रेंटल्स में आपका बुकिंग ऑर्डर ORD-{order.pk:06d} "
            f"({count} सेवाएँ: {refs}) प्राप्त हो गया है। कार्यालय समय और दर की पुष्टि करेगा। धन्यवाद।"
        )
    else:
        body = (
            f"Hello {farmer.name}, your booking order ORD-{order.pk:06d} ({count} service(s): {refs}) "
            f"has been received by Dharti Agri Rentals. Dispatch will confirm schedule and final rates."
        )
    return Notice.objects.get_or_create(
        key=f"order_ack:{order.pk}",
        defaults={
            "request": None,
            "recipient": order.phone,
            "kind": "order_ack",
            "body": body,
        },
    )

SERVICES = {
    "tractor": ("ट्रैक्टर", "घंटा"),
    "rotavator": ("ट्रैक्टर और रोटावेटर", "घंटा"),
    "drill": ("ट्रैक्टर और सीड ड्रिल", "एकड़"),
    "combine": ("कंबाइन", "एकड़"),
    "reaper": ("रीपर", "एकड़"),
    "tool": ("उपकरण", "दिन"),
}
STANDALONE_SERVICES = {
    "rotavator": ("रोटावेटर", "घंटा"),
    "drill": ("सीड ड्रिल", "एकड़"),
}
TITLES = {"confirmation": "बुकिंग पक्की है", "change": "बुकिंग बदली गई है",
          "cancel": "बुकिंग रद्द की गई है"}
NEXT = {
    "sending": {"queued", "sent", "delivered", "read", "failed", "uncertain"},
    "queued": {"sent", "delivered", "read", "failed"},
    "sent": {"delivered", "read", "failed"},
    "delivered": {"read"},
}


def key(row, kind):
    return f"booking:{row.pk}:{row.version}:{kind}"


def service_notice_label(code):
    et = EquipmentType.objects.filter(code=code).first()
    if et is not None:
        if code in STANDALONE_SERVICES and not et.requires_tractor:
            return STANDALONE_SERVICES[code]
        if code in SERVICES:
            return SERVICES[code]
        _, unit = SERVICES.get(et.behavior, ("सेवा", "घंटा"))
        return et.name, unit
    return SERVICES.get(code, (code, "घंटा"))


def enqueue(row, kind, start):
    if not connection.in_atomic_block:
        raise RuntimeError("Enqueue inside the booking command")
    service, unit = service_notice_label(row.service)
    local = timezone.localtime(start)
    body = (f"{row.farmer.name} जी, आपकी {TITLES[kind]}। {service}, "
            f"{local:%d/%m/%Y %H:%M} IST। दर ₹{row.rate:,.2f} प्रति {unit}। संदर्भ {row.pk}।")
    if kind == "change" and row.state == "queued":
        body = (f"{row.farmer.name} जी, मशीन खराब होने से {service} की "
                f"{local:%d/%m/%Y %H:%M} IST की बुकिंग प्रभावित हुई है। "
                f"आपका क्रम सुरक्षित है। नए समय की पुष्टि अलग से होगी। संदर्भ {row.pk}।")
    Notice.objects.filter(request=row, state__in=["pending", "failed"]).exclude(
        key=key(row, kind)).update(state="suppressed")
    notice, _ = Notice.objects.get_or_create(key=key(row, kind), defaults={
        "kind": kind, "request": row, "recipient": row.phone, "body": body,
    })
    return notice


def lookup(pk):
    return Notice.objects.select_related("request").filter(pk=pk, kind__in=[*TITLES, "reply"]).first()


def read_notice(actor, notice_id):
    require_role(active_actor(actor.pk), "DO")
    notice = lookup(notice_id)
    if not notice:
        raise Problem(404, "not_found", "Message unavailable.")
    return {"id": notice.pk, "kind": notice.kind, "body": notice.body, "state": notice.state,
            "recipient": "••••" + notice.recipient[-4:], "sid": notice.sid}


def claim_notice(actor, token, notice_id):
    dispatch = {}

    def apply(sender, notice):
        if notice.state not in ("pending", "failed"):
            raise Problem(409, "already_closed", "Message already handled.")
        row = notice.request
        expected = "cancelled" if notice.kind == "cancel" else "reserved"
        if notice.kind == "change" and row and row.state == "queued":
            expected = "queued"
        if (not row or row.state != expected or notice.key != key(row, notice.kind)
                or notice.recipient != row.phone or not row.farmer_id
                or notice.recipient != row.farmer.phone):
            notice.state = "suppressed"
        else:
            notice.sender = sender
            notice.state = "sending"
            notice.sid = None
            dispatch.update(recipient=notice.recipient, body=notice.body)
        notice.save(update_fields=["state", "sender", "sid"])
        return notice.pk, notice.state

    ack = execute(actor_id=actor.pk, roles="DO", token=token, action="claim_notice",
                  subject=f"notice:{notice_id}", payload={}, scope=lambda _: lookup(notice_id),
                  apply=apply)
    # execute returns only the stored acknowledgement on replay.
    return {**ack, **dispatch}


def record_result(actor, token, notice_id, state, sid):
    if (not isinstance(state, str) or (sid is not None and
            (not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_./+=-]{1,255}", sid)))
            or (not sid and state not in ("uncertain", "failed"))):
        raise Problem(400, "malformed", "Check delivery status and reference.")

    def apply(sender, notice):
        if (state not in NEXT.get(notice.state, ()) or (notice.sid and sid != notice.sid)
                or (notice.state == "sending" and notice.sender_id != sender.pk)):
            raise Problem(409, "already_closed", "Cannot apply this delivery update.")
        if sid and Notice.objects.exclude(pk=notice.pk).filter(sid=sid).exists():
            raise Problem(409, "duplicate_reference", "Reference already used.")
        notice.state = state
        notice.sid = sid
        if not notice.sent and state in ("sent", "delivered", "read"):
            notice.sent = timezone.now()
        notice.save(update_fields=["state", "sid", "sent"])
        return notice.pk, state

    return execute(actor_id=actor.pk, roles="DO", token=token, action="notice_result",
                   subject=f"notice:{notice_id}", payload={"state": state, "sid": sid},
                   scope=lambda _: lookup(notice_id), apply=apply)


def list_notices(actor, *, page, sort, kind=None):
    require_role(actor, "DO")
    query = Notice.objects.filter(request__isnull=False, kind__in=TITLES)
    if kind and kind != "booking":
        query = query.filter(kind=kind)
    offset = (page - 1) * 25
    rows = list(query.order_by(sort)[offset:offset + 26])
    return {"items": [dict(id=n.pk, request=n.request_id, kind=n.kind, body=n.body,
                           recipient_hint="***" + n.recipient[-4:], state=n.state)
                      for n in rows[:25]], "has_more": len(rows) > 25}
