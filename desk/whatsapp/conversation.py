"""Run only inside the desk owner's local transaction. No provider calls."""
from datetime import date

from .contracts import (
    Booking, BusinessServiceContract, Decision, Incoming, Profile, Registration,
    ReviewRequired, Session, WriteResult,
)
from .responses import render
from .schemas import EQUIPMENT, GeminiExtraction, resolve_date

YES = {"yes", "അതെ", "हाँ", "हां"}
NO = {"no", "ഇല്ല", "नहीं"}
SKIP = {"skip", "don't know", "don’t know", "dont know", "i don't know", "അറിയില്ല",
        "ഒഴിവാക്കുക", "नहीं पता", "पता नहीं"}
HUMAN = {"human", "agent", "staff", "ജീവനക്കാരൻ", "कर्मचारी"}


def handoff(session, code):
    session.state = "human_handoff"
    return Decision(session, render(session.language, "handoff"), code)


def command(session, incoming):
    value = (incoming.text or "").strip().casefold()
    if value in HUMAN:
        return "human"
    if session.state == "awaiting_farmer_confirmation":
        if value in YES:
            return "yes"
        if value in NO:
            return "no"
    if session.state == "awaiting_optional_acreage" and value in SKIP:
        return "skip"
    return None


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
    if action == "no":
        return Decision(Session(language=session.language), render(session.language, "cancelled"))

    if facts is not None:
        if facts.language in ("en", "ml", "hi"):
            session.language = facts.language
        if facts.confidence < threshold or facts.needs_clarification:
            return Decision(session, render(session.language, "unclear"))
        if session.state == "awaiting_farmer_confirmation":
            # Only an explicit text confirmation can authorize registration.
            return summary(session)
        if facts.intent == "general_question" or (
            facts.intent == "unknown" and session.state in ("checking_farmer", "registered")
        ):
            return Decision(session, render(session.language, "help"))
        if facts.intent in ("booking", "registration_and_booking"):
            session.wants_booking = True

    farmer_id = business.find_farmer_by_phone(incoming.phone_number)
    if session.farmer_id is not None and session.farmer_id != farmer_id:
        raise ReviewRequired
    if farmer_id is not None:
        profile = Profile.model_validate(business.get_farmer_details(farmer_id))
        if profile.farmer_id != farmer_id or session.state == "awaiting_farmer_confirmation":
            raise ReviewRequired
        session.farmer_id = farmer_id
        # Use the authoritative ID. Never write model guesses back into saved profiles.
        session.farmer = Session().farmer
    elif session.state in ("checking_farmer", "registered"):
        session.state = "new_farmer"

    if farmer_id is None and facts is not None:
        for field, value in facts.farmer.model_dump(exclude_none=True).items():
            if getattr(session.farmer, field) is None:
                setattr(session.farmer, field, value)

    request = session.request
    if facts is not None and session.wants_booking:
        details = facts.request.model_dump(exclude_none=True)
        if "booking_date" in details:
            resolved = resolve_date(details["booking_date"], incoming.sent_at.date())
            details["booking_date"] = resolved.isoformat() if resolved and resolved >= today else None
        for field, value in details.items():
            setattr(request, field, value)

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
        session.farmer = Session().farmer
        session.skipped_acres = False
        registered = True

    if not session.wants_booking:
        session.state = "registered"
        return Decision(session, render(session.language, "registered" if registered else "known"))

    def ask(key):
        session.state = "awaiting_booking_details"
        prefix = render(session.language, "registered") + " " if registered else ""
        return Decision(session, prefix + render(session.language, key))

    if not request.equipment_type:
        return ask("equipment")
    if not request.booking_date or date.fromisoformat(request.booking_date) < today:
        request.booking_date = None
        return ask("date")

    session.state = "processing_booking"
    # The booking service must atomically allocate machine AND operator.
    result = WriteResult.model_validate(business.create_booking(Booking(
        **request.model_dump(), farmer_id=farmer_id, phone_number=incoming.phone_number,
        replay_key=incoming.key("book"),
    )))
    if not result.success:
        if result.reason == "unavailable":
            request.booking_date = None
            request.preferred_time = None
            return ask("unavailable")
        return handoff(session, "booking_review")
    if not result.reference:
        raise ReviewRequired
    reply = render(session.language, "booked", date=request.booking_date, ref=result.reference)
    if registered:
        reply = render(session.language, "registered") + " " + reply
    return Decision(Session(language=session.language, state="registered", farmer_id=farmer_id), reply)
