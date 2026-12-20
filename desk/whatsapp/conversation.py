"""Run only inside the desk owner's local transaction. No provider calls."""
from datetime import date, datetime

from .contracts import (
    Booking, BusinessServiceContract, Decision, Incoming, Profile, Registration,
    ReviewRequired, Session, WriteResult,
)
from .responses import equipment_label, render, unit_label
from .schemas import (
    DEFAULT_DURATION_MINUTES, EQUIPMENT, EQUIPMENT_TO_SERVICE, IST,
    GeminiExtraction, format_duration, resolve_date, resolve_time,
)

YES = {"yes", "y", "confirm", "confirmed", "ok", "okay", "sure", "അതെ", "हाँ", "हां", "हा", "जी", "ठीक है"}
NO = {"no", "n", "cancel", "stop booking", "ഇല്ല", "नहीं", "रद्द"}
SKIP = {"skip", "don't know", "don’t know", "dont know", "i don't know", "അറിയില്ല",
        "ഒഴിവാക്കുക", "नहीं पता", "पता नहीं"}
HUMAN = {"human", "agent", "staff", "help me", "ജീവനക്കാരൻ", "कर्मचारी"}
GREETINGS = {
    "hi", "hii", "hiii", "hello", "helo", "hey", "namaste", "namaskar", "namaskaram",
    "good morning", "good afternoon", "good evening", "start", "menu", "help", "info", "services",
    "नमस्ते", "नमस्कार", "हैलो", "हेलो", "हाय", "मदद", "सेवा",
    "നമസ്കാരം", "ഹലോ", "ഹായ്", "സഹായം",
}
IDLE_STATES = ("checking_farmer", "new_farmer", "registered")
CONFIRM_STATES = ("awaiting_farmer_confirmation", "awaiting_booking_confirmation")


def _detect_greeting_language(text: str, current: str) -> str:
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return "hi"
    if any("\u0d00" <= ch <= "\u0d7f" for ch in text):
        return "ml"
    return current


def handoff(session, code):
    session.state = "human_handoff"
    return Decision(session, render(session.language, "handoff"), code)


def command(session, incoming):
    value = (incoming.text or "").strip().casefold().rstrip(".!?")
    if value in HUMAN:
        return "human"
    if session.state in CONFIRM_STATES:
        if value in YES:
            return "yes"
        if value in NO:
            return "no"
        if value in GREETINGS:
            return "greeting_active"
    if session.state in IDLE_STATES and value in GREETINGS:
        return "greeting"
    if session.state == "awaiting_optional_acreage" and value in SKIP:
        return "skip"
    return None


def _effective_duration(request) -> int:
    if request.duration_minutes:
        return request.duration_minutes
    service = EQUIPMENT_TO_SERVICE.get(request.equipment_type or "", "drill")
    return DEFAULT_DURATION_MINUTES.get(service, 120)


def _format_rate(language: str, details: dict | None, service: str) -> str:
    if details and details.get("rate"):
        unit = details.get("unit") or ("hour" if service == "rotavator" else "day" if service == "tool" else "acre")
        return f"₹{details['rate']} / {unit_label(language, unit)}"
    return "Confirmed by office" if language == "en" else ("ऑफिस द्वारा पुष्टि" if language == "hi" else "ഓഫീസ് സ്ഥിരീകരിക്കും")


def _format_extra(session: Session, details: dict | None) -> str:
    lines = []
    if session.request.tool_subtype:
        tool_name = "Sprayer (SPR)" if session.request.tool_subtype == "SPR" else "Water Pump (PMP)"
        lines.append(f"• Tool: {tool_name}")
    if session.request.crop_type:
        lines.append(f"• Crop: {session.request.crop_type}")
    if details and details.get("plot"):
        lines.append(f"• Field: {details['plot']}")
    return ("\n" + "\n".join(lines)) if lines else ""


def _build_booking_dto(session: Session, farmer_id: str, incoming: Incoming, action: str) -> Booking:
    request = session.request
    return Booking(
        farmer_id=farmer_id,
        phone_number=incoming.phone_number,
        equipment_type=request.equipment_type,
        booking_date=request.booking_date,
        preferred_time=request.preferred_time,
        duration_minutes=_effective_duration(request),
        tool_subtype=request.tool_subtype,
        field_acres=session.farmer.field_acres,
        crop_type=request.crop_type,
        additional_notes=request.additional_notes,
        replay_key=incoming.key(action),
    )


def _suggestion_text(suggestion: str | None) -> str:
    return f"\n{suggestion}" if suggestion else ""


def _booking_summary(session: Session, details: dict | None = None) -> Decision:
    session.state = "awaiting_booking_confirmation"
    request = session.request
    service = EQUIPMENT_TO_SERVICE.get(request.equipment_type or "", "")
    start_time = resolve_time(request.preferred_time)
    duration = _effective_duration(request)
    reply = render(
        session.language,
        "booking_summary",
        equipment=equipment_label(session.language, request.equipment_type or ""),
        date=request.booking_date or "—",
        time=start_time.strftime("%H:%M"),
        duration=format_duration(duration),
        extra=_format_extra(session, details),
        rate=_format_rate(session.language, details, service),
    )
    return Decision(session, reply)


def summary(session):
    session.state = "awaiting_farmer_confirmation"
    draft = session.farmer
    message = render(
        session.language, "summary", name=draft.name, village=draft.village,
        acres=str(draft.field_acres) if draft.field_acres is not None else "—",
    )
    if session.wants_booking:
        request = session.request
        message = render(
            session.language, "pending", equipment=request.equipment_type or "—",
            date=request.booking_date or "—", time=request.preferred_time or "—",
        ) + "\n" + message
    return Decision(session, message)


def advance(session: Session, incoming: Incoming, facts: GeminiExtraction | None,
            business: BusinessServiceContract, today: date, threshold: float) -> Decision:
    action = command(session, incoming)
    if action == "human":
        return handoff(session, "requested")

    if action == "greeting":
        session.language = _detect_greeting_language(incoming.text or "", session.language)
        return Decision(session, render(session.language, "help"))

    if action == "greeting_active":
        return Decision(session, render(session.language, "greeting_active"))

    if session.state == "awaiting_farmer_confirmation" and action == "no":
        return Decision(Session(language=session.language), render(session.language, "cancelled"))

    if session.state == "awaiting_booking_confirmation" and action == "no":
        return Decision(
            Session(language=session.language, state="registered", farmer_id=session.farmer_id),
            render(session.language, "booking_cancelled"),
        )

    was_confirming_booking = session.state == "awaiting_booking_confirmation"

    if facts is not None:
        if facts.language in ("en", "ml", "hi"):
            session.language = facts.language
        if facts.confidence < threshold or facts.needs_clarification:
            return Decision(session, render(session.language, "unclear"))
        if session.state == "awaiting_farmer_confirmation":
            # Only an explicit text confirmation can authorize registration.
            return summary(session)
        if not was_confirming_booking and (
            facts.intent == "general_question"
            or (facts.intent == "unknown" and session.state in IDLE_STATES)
        ):
            return Decision(session, render(session.language, "help"))
        if facts.intent in ("booking", "registration_and_booking"):
            session.wants_booking = True

    farmer_id = business.find_farmer_by_phone(incoming.phone_number)
    if session.farmer_id is not None and session.farmer_id != farmer_id:
        raise ReviewRequired
    profile = None
    if farmer_id is not None:
        profile = Profile.model_validate(business.get_farmer_details(farmer_id))
        if profile.farmer_id != farmer_id or session.state == "awaiting_farmer_confirmation":
            raise ReviewRequired
        session.farmer_id = farmer_id
        # Keep newly supplied field_acres temporarily ONLY if the farmer has no plot yet.
        if facts is not None and profile.field_acres is None and facts.farmer.field_acres is not None:
            session.farmer.field_acres = facts.farmer.field_acres
        elif profile.field_acres is not None:
            session.farmer = Session().farmer
    elif session.state in ("checking_farmer", "registered"):
        session.state = "new_farmer"

    if farmer_id is None and facts is not None:
        for field, value in facts.farmer.model_dump(exclude_none=True).items():
            if getattr(session.farmer, field) is None:
                setattr(session.farmer, field, value)

    request = session.request
    if facts is not None and (session.wants_booking or was_confirming_booking):
        details = facts.request.model_dump(exclude_none=True)
        if "booking_date" in details:
            resolved = resolve_date(details["booking_date"], incoming.sent_at.astimezone(IST).date())
            details["booking_date"] = resolved.isoformat() if resolved and resolved >= today else None
            if details["booking_date"] is None:
                request.booking_date = None
        for field, value in details.items():
            if field == "additional_notes" and value and request.additional_notes:
                if value not in request.additional_notes:
                    merged = f"{request.additional_notes}; {value}"
                    request.additional_notes = merged[:500]
            else:
                setattr(request, field, value)
        # Switching away from small_tools clears tool_subtype.
        if request.equipment_type and request.equipment_type != "small_tools":
            request.tool_subtype = None
        if facts.transcript:
            transcript_note = f"Transcript: {facts.transcript.strip()}"
            if not request.additional_notes:
                request.additional_notes = transcript_note[:500]
            elif transcript_note not in request.additional_notes:
                request.additional_notes = f"{request.additional_notes} | {transcript_note}"[:500]
        if was_confirming_booking:
            session.wants_booking = True

    if session.wants_booking and request.equipment_type is not None:
        if request.equipment_type not in EQUIPMENT.intersection(business.get_equipment_choices()):
            request.equipment_type = None
            request.additional_notes = "Equipment requires clarification."
            session.state = "awaiting_booking_details"
            return Decision(session, render(session.language, "equipment"))

    registered = False
    if farmer_id is None:
        draft = session.farmer
        if action == "skip":
            session.skipped_acres = True
        if draft.name is None:
            session.state = "awaiting_name"
            return Decision(session, render(session.language, "name"))
        if draft.village is None:
            session.state = "awaiting_village"
            return Decision(session, render(session.language, "village"))
        if draft.field_acres is None and not session.skipped_acres:
            session.state = "awaiting_optional_acreage"
            return Decision(session, render(session.language, "acres"))
        if action != "yes":
            return summary(session)

        result = WriteResult.model_validate(business.register_farmer(Registration(
            **draft.model_dump(), phone_number=incoming.phone_number, replay_key=incoming.key("register")
        )))
        if not result.success:
            return handoff(session, "registration_review")
        if not result.reference:
            raise ReviewRequired
        farmer_id = session.farmer_id = result.reference
        profile = Profile.model_validate(business.get_farmer_details(farmer_id))
        session.farmer = Session().farmer
        session.skipped_acres = False
        registered = True

    if not session.wants_booking:
        session.state = "registered"
        return Decision(session, render(session.language, "registered" if registered else "known"))

    def ask(key, **kwargs):
        session.state = "awaiting_booking_details"
        prefix = render(session.language, "registered") + " " if registered else ""
        return Decision(session, prefix + render(session.language, key, **kwargs))

    if not request.equipment_type:
        return ask("equipment")
    if request.equipment_type == "small_tools" and not request.tool_subtype:
        return ask("tool_type")
    if not request.booking_date or date.fromisoformat(request.booking_date) < today:
        request.booking_date = None
        return ask("date")

    # Reject a start timestamp that is already in the past for today (only if preferred_time was given).
    booking_day = date.fromisoformat(request.booking_date)
    start_time = resolve_time(request.preferred_time)
    start_dt = datetime.combine(booking_day, start_time, tzinfo=IST)
    if booking_day == today and request.preferred_time and start_dt < incoming.sent_at.astimezone(IST):
        request.preferred_time = None
        return ask("past_time")

    # For non-tool work, ensure the farmer has a plot OR provided field_acres.
    if request.equipment_type != "small_tools" and profile and profile.field_acres is None:
        if session.farmer.field_acres is None:
            return ask("booking_acres")

    booking_dto = _build_booking_dto(session, farmer_id, incoming, "book")

    # Only execute the booking when the farmer explicitly replied YES while confirming the booking!
    if was_confirming_booking and action == "yes":
        session.state = "processing_booking"
        result = WriteResult.model_validate(business.create_booking(booking_dto))
        if not result.success:
            if result.reason == "unavailable":
                request.booking_date = None
                request.preferred_time = None
                return ask("unavailable_suggest", suggestion=_suggestion_text(result.suggestion))
            return handoff(session, "booking_review")
        if not result.reference:
            raise ReviewRequired
        info = result.details or {}
        service = EQUIPMENT_TO_SERVICE.get(request.equipment_type, "")
        unit_code = f"\n• Assigned: {info['unit_code']}" if info.get("unit_code") else ""
        reply = render(
            session.language,
            "booked_detail",
            ref=result.reference,
            equipment=equipment_label(session.language, request.equipment_type),
            date=info.get("date") or request.booking_date,
            time=info.get("time") or start_time.strftime("%H:%M"),
            duration=format_duration(_effective_duration(request)),
            rate=_format_rate(session.language, info, service),
            unit_code=unit_code,
        )
        return Decision(Session(language=session.language, state="registered", farmer_id=farmer_id), reply)

    # Preview availability BEFORE asking the farmer to confirm!
    checker = getattr(business, "check_availability", None)
    preview_details = None
    if checker is not None:
        check = WriteResult.model_validate(checker(booking_dto))
        if not check.success:
            if check.reason == "unavailable":
                request.booking_date = None
                request.preferred_time = None
                return ask("unavailable_suggest", suggestion=_suggestion_text(check.suggestion))
            return handoff(session, "booking_review")
        preview_details = check.details

    prefix = (render(session.language, "registered") + "\n") if registered else ""
    decision = _booking_summary(session, preview_details)
    return Decision(decision.session, prefix + decision.reply, decision.error)
