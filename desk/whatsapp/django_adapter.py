"""Desk/Field business adapter for WhatsApp voice bookings.

All mutating operations run inside the caller's Gate(pk=1) transaction.
Never makes outbound network calls.
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid5, NAMESPACE_URL

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.models import Q
from django.utils import timezone

from desk.booking import transition
from desk.bundles import bundle_for, interval, overlaps, unavailable, validate
from desk.catalog import business as get_business
from desk.models import (
    Deal, EquipmentType, Event, Farmer, Notice, Plot, Request, Resource, Slot, Village,
)
from desk.notices import enqueue
from field.models import Machine
from field.queries import occupied_tools
from shared.commands import lock_gate
from shared.errors import Problem
from .contracts import Booking, Profile, Registration, ReviewRequired, WriteResult
from .schemas import (
    DEFAULT_DURATION_MINUTES, EQUIPMENT_TO_SERVICE, IST, SERVICE_TO_EQUIPMENT,
    resolve_time,
)

CANDIDATE_HOURS = (6, 9, 12, 15)


def _require_gate():
    if not connection.in_atomic_block:
        raise RuntimeError("WhatsApp business writes must run inside the gated transaction.")
    lock_gate()


def _system_actor(farmer: Farmer):
    if farmer.user_id and farmer.user.is_active:
        return farmer.user
    User = get_user_model()
    actor = (
        User.objects.filter(is_active=True, groups__name__in=("O", "D"))
        .order_by("pk")
        .first()
    )
    if actor is None:
        actor = User.objects.filter(is_active=True).order_by("pk").first()
    if actor is None:
        raise ReviewRequired("No active staff user available for audit event.")
    return actor


def _service_rate(service: str, village_id: int) -> tuple[Decimal | None, Deal | None]:
    deal = Deal.objects.filter(village_id=village_id, service=service).order_by("pk").first()
    if deal:
        return deal.rate, deal
    terms = get_business()
    value = getattr(terms, service, None)
    if value is None:
        return None, None
    return Decimal(str(value)), None


def _rate_unit(service: str) -> str:
    if service == "rotavator":
        return "hour"
    if service == "tool":
        return "day"
    return "acre"


def _candidate_resources(service: str, tool_subtype: str | None, left: datetime, right: datetime):
    """Return a free resource bundle ID list for [left, right), or None if unavailable."""
    needed_kinds = bundle_for(service)
    if not needed_kinds:
        return None
    if not EquipmentType.objects.filter(code=service, active=True).exists():
        return None

    all_candidates = list(
        Resource.objects.filter(kind__in=set(needed_kinds), active=True)
        .select_related("operator")
        .order_by("pk")
    )
    if not all_candidates:
        return None

    candidate_ids = [r.pk for r in all_candidates]
    down_or_busy = unavailable(candidate_ids)
    if service == "tool":
        down_or_busy.update(occupied_tools(candidate_ids))

    overlapping_ids = set(
        Slot.objects.filter(
            resource_id__in=candidate_ids,
            released=None,
            start__lt=right,
            end__gt=left,
        ).values_list("resource_id", flat=True)
    )
    inactive_types = set(
        EquipmentType.objects.filter(active=False).values_list("code", flat=True)
    )

    by_kind = {}
    for unit in all_candidates:
        if unit.pk in down_or_busy or unit.pk in overlapping_ids:
            continue
        if unit.kind != "operator" and unit.type_code in inactive_types:
            continue
        if unit.operator_id:
            if not unit.operator.is_active:
                continue
            if not unit.operator.groups.filter(name="F").exists():
                continue
        if service == "tool" and tool_subtype and not unit.code.startswith(tool_subtype):
            continue
        by_kind.setdefault(unit.kind, []).append(unit)

    bundle = []
    for kind in needed_kinds:
        choices = by_kind.get(kind)
        if not choices:
            return None
        bundle.append(choices[0])
    return bundle


def _suggest_alternatives(service: str, tool_subtype: str | None, requested_day: date, duration: int, travel: int):
    now = timezone.now().astimezone(IST)
    suggestions = []
    for offset in range(0, 4):
        day = requested_day + timedelta(days=offset)
        for hour in CANDIDATE_HOURS:
            candidate_start = datetime.combine(day, time(hour, 0), tzinfo=IST)
            if candidate_start <= now:
                continue
            left = candidate_start - timedelta(minutes=travel)
            right = candidate_start + timedelta(minutes=duration)
            if _candidate_resources(service, tool_subtype, left, right):
                suggestions.append(candidate_start.strftime("%d %b %Y %H:%M IST"))
                if len(suggestions) >= 3:
                    return suggestions
    return suggestions


def _booking_window(data: Booking):
    service = EQUIPMENT_TO_SERVICE.get(data.equipment_type)
    if not service:
        return None
    booking_day = date.fromisoformat(data.booking_date)
    start_time = resolve_time(data.preferred_time)
    start_dt = datetime.combine(booking_day, start_time, tzinfo=IST)
    travel = 0 if service == "tool" else 30
    duration = data.duration_minutes or DEFAULT_DURATION_MINUTES.get(service, 120)
    left = start_dt - timedelta(minutes=travel)
    right = start_dt + timedelta(minutes=duration)
    return service, booking_day, start_dt, duration, travel, left, right


class DjangoBusinessAdapter:
    def find_farmer_by_phone(self, phone_number: str) -> str | None:
        matches = list(Farmer.objects.filter(phone=phone_number).values_list("pk", flat=True)[:2])
        if len(matches) > 1:
            raise ReviewRequired("Multiple farmer records share this phone number.")
        return str(matches[0]) if matches else None

    def get_farmer_details(self, farmer_id: str) -> Profile:
        farmer = Farmer.objects.select_related("village").filter(pk=int(farmer_id)).first()
        if farmer is None:
            raise ReviewRequired("Farmer record unavailable.")
        plot = Plot.objects.filter(farmer=farmer).order_by("pk").first()
        return Profile(
            farmer_id=str(farmer.pk),
            name=farmer.name,
            village=farmer.village.name,
            field_acres=float(plot.acres) if plot else None,
        )

    def get_equipment_choices(self):
        active = EquipmentType.objects.filter(active=True).values_list("code", flat=True)
        return [SERVICE_TO_EQUIPMENT[code] for code in active if code in SERVICE_TO_EQUIPMENT]

    def check_availability(self, data: Booking) -> WriteResult:
        window = _booking_window(data)
        if window is None:
            return WriteResult(success=False, reason="review")
        service, booking_day, start_dt, duration, travel, left, right = window
        farmer = Farmer.objects.select_related("village").filter(pk=int(data.farmer_id)).first()
        if farmer is None:
            return WriteResult(success=False, reason="review")
        plot = Plot.objects.filter(farmer=farmer).order_by("pk").first()
        village_id = plot.village_id if (plot and service != "tool") else farmer.village_id
        rate, _ = _service_rate(service, village_id)
        if rate is None:
            return WriteResult(success=False, reason="review")

        bundle = _candidate_resources(service, data.tool_subtype, left, right)
        if not bundle:
            alts = _suggest_alternatives(service, data.tool_subtype, booking_day, duration, travel)
            suggestion = (
                "Available alternatives: " + ", ".join(alts) + "."
                if alts else "No open slots found in the next 3 days."
            )
            return WriteResult(success=False, reason="unavailable", suggestion=suggestion)

        unit_code = bundle[0].code
        return WriteResult(
            success=True,
            details={
                "date": start_dt.strftime("%Y-%m-%d"),
                "time": start_dt.strftime("%H:%M"),
                "rate": f"{rate:.2f}",
                "unit": _rate_unit(service),
                "unit_code": unit_code,
                "plot": f"{plot.label} ({plot.acres.normalize():f} ac)" if (plot and service != "tool") else None,
            },
        )

    def register_farmer(self, data: Registration) -> WriteResult:
        _require_gate()
        village_name = data.village.strip()
        village = Village.objects.filter(name__iexact=village_name).order_by("pk").first()
        if village is None:
            # Register unknown villages as acres-only (factor=None) so dispatch can verify later.
            village, _ = Village.objects.get_or_create(
                district="General",
                name=village_name.title(),
                defaults={"factor": None},
            )
        existing = Farmer.objects.filter(phone=data.phone_number).first()
        if existing:
            return WriteResult(success=True, reference=str(existing.pk))
        farmer = Farmer.objects.create(
            name=data.name.strip(),
            phone=data.phone_number,
            village=village,
        )
        if data.field_acres:
            acres = Decimal(str(data.field_acres)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
            Plot.objects.create(
                farmer=farmer,
                village=village,
                label="Main field",
                original=acres,
                unit="acre",
                factor=Decimal("1"),
                acres=acres,
            )
        actor = _system_actor(farmer)
        Event.objects.get_or_create(
            actor=actor,
            token=uuid5(NAMESPACE_URL, data.replay_key),
            defaults={
                "digest": data.replay_key,
                "action": "wa_register_farmer",
                "subject": f"farmer:{farmer.pk}",
                "result": {"id": farmer.pk, "status": "created"},
            },
        )
        return WriteResult(success=True, reference=str(farmer.pk))

    def create_booking(self, data: Booking) -> WriteResult:
        _require_gate()
        window = _booking_window(data)
        if window is None:
            return WriteResult(success=False, reason="review")
        service, booking_day, start_dt, duration, travel, left, right = window

        farmer = Farmer.objects.select_related("village").filter(pk=int(data.farmer_id)).first()
        if farmer is None or farmer.phone != data.phone_number:
            return WriteResult(success=False, reason="review")

        actor = _system_actor(farmer)
        token = uuid5(NAMESPACE_URL, data.replay_key)
        prior = Event.objects.filter(actor=actor, token=token).first()
        if prior:
            row = Request.objects.filter(pk=prior.result["id"]).first()
            if row:
                return WriteResult(
                    success=True,
                    reference=str(row.pk),
                    details={
                        "date": start_dt.strftime("%Y-%m-%d"),
                        "time": start_dt.strftime("%H:%M"),
                        "rate": f"{row.rate:.2f}" if row.rate else None,
                        "unit": _rate_unit(service),
                    },
                )

        plot = None
        crop = None
        if service != "tool":
            plot = Plot.objects.filter(farmer=farmer).order_by("pk").first()
            if plot is None:
                if not data.field_acres:
                    return WriteResult(success=False, reason="review")
                acres = Decimal(str(data.field_acres)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
                plot = Plot.objects.create(
                    farmer=farmer,
                    village=farmer.village,
                    label="Main field",
                    original=acres,
                    unit="acre",
                    factor=Decimal("1"),
                    acres=acres,
                )
            crop = (data.crop_type or "unspecified").strip()[:255]

        village_id = plot.village_id if plot else farmer.village_id
        rate, deal = _service_rate(service, village_id)
        if rate is None:
            return WriteResult(success=False, reason="review")

        bundle = _candidate_resources(service, data.tool_subtype, left, right)
        if not bundle:
            alts = _suggest_alternatives(service, data.tool_subtype, booking_day, duration, travel)
            suggestion = (
                "Available alternatives: " + ", ".join(alts) + "."
                if alts else "No open slots found in the next 3 days."
            )
            return WriteResult(success=False, reason="unavailable", suggestion=suggestion)

        bundle_ids = [u.pk for u in bundle]
        note_parts = ["Booked via WhatsApp voice/text."]
        if data.additional_notes:
            note_parts.append(data.additional_notes[:400])
        row = Request.objects.create(
            phone=farmer.phone,
            channel="voice",
            note=" ".join(note_parts),
            farmer=farmer,
            plot=plot,
            crop=crop,
            service=service,
            tool_type=data.tool_subtype if service == "tool" else None,
            desired=start_dt,
            latest=right + timedelta(hours=2),
            duration=duration,
            travel=travel,
            deal=deal,
            rate=rate,
            state="queued",
            version=2,
        )

        # Authoritative bundle validation (overlap, active, down, role checks).
        try:
            checked_left, checked_right = validate(row, start_dt, bundle_ids)
        except Problem:
            alts = _suggest_alternatives(service, data.tool_subtype, booking_day, duration, travel)
            suggestion = (
                "Available alternatives: " + ", ".join(alts) + "."
                if alts else "No open slots found in the next 3 days."
            )
            row.delete()
            return WriteResult(success=False, reason="unavailable", suggestion=suggestion)

        Slot.objects.bulk_create([
            Slot(request=row, resource_id=pk, start=checked_left, end=checked_right, reason="booking")
            for pk in bundle_ids
        ])
        for unit in bundle:
            if unit.kind in ("tractor", "combine", "reaper"):
                Machine.objects.get_or_create(resource_id=unit.pk)

        transition(row, "reserved")
        notice = enqueue(row, "confirmation", start_dt)
        Event.objects.create(
            actor=actor,
            token=token,
            digest=data.replay_key,
            action="wa_create_booking",
            subject=f"request:{row.pk}",
            result={"id": row.pk, "status": "reserved", "notice": notice.pk},
        )

        return WriteResult(
            success=True,
            reference=str(row.pk),
            details={
                "date": start_dt.strftime("%Y-%m-%d"),
                "time": start_dt.strftime("%H:%M"),
                "rate": f"{rate:.2f}",
                "unit": _rate_unit(service),
                "unit_code": bundle[0].code,
                "notice_id": notice.pk,
                "plot": f"{plot.label} ({plot.acres.normalize():f} ac)" if plot else None,
            },
        )
