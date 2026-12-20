"""Model output is untrusted. No sender identity is part of this schema."""
import re
from datetime import date, time, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

IST = ZoneInfo("Asia/Kolkata")
EQUIPMENT = frozenset({
    "tractor_rotavator", "seed_drill", "combine_harvester", "straw_reaper", "small_tools",
})
EQUIPMENT_TO_SERVICE = {
    "tractor_rotavator": "rotavator",
    "seed_drill": "drill",
    "combine_harvester": "combine",
    "straw_reaper": "reaper",
    "small_tools": "tool",
}
SERVICE_TO_EQUIPMENT = {value: key for key, value in EQUIPMENT_TO_SERVICE.items()}
DEFAULT_DURATION_MINUTES = {
    "rotavator": 240,
    "drill": 120,
    "combine": 120,
    "reaper": 120,
    "tool": 1440,
}
IDENTITY = {"phone", "phone_number", "sender_phone", "sender_phone_number", "wa_id", "id"}
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100,
                                          pattern=r"^[^\x00-\x1f\x7f]+$")]
Acres = Annotated[float, Field(gt=0, allow_inf_nan=False)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, validate_assignment=True,
                              hide_input_in_errors=True)


class ExtractionModel(StrictModel):
    @model_validator(mode="before")
    @classmethod
    def remove_identity(cls, obj):
        if isinstance(obj, dict):
            return {k: v for k, v in obj.items() if k not in IDENTITY}
        return obj


class FarmerFields(ExtractionModel):
    name: ShortText | None
    village: ShortText | None
    field_acres: Acres | None


class RequestFields(ExtractionModel):
    equipment_type: ShortText | None
    booking_date: ShortText | None
    preferred_time: ShortText | None
    duration_minutes: Annotated[int, Field(ge=15, le=43200)] | None = None
    tool_subtype: Literal["SPR", "PMP"] | None = None
    crop_type: ShortText | None
    additional_notes: Annotated[str, Field(max_length=500)] | None


class GeminiExtraction(ExtractionModel):
    farmer: FarmerFields
    request: RequestFields
    intent: Literal["registration", "booking", "registration_and_booking", "general_question", "unknown"]
    language: Literal["en", "ml", "hi", "mixed", "unknown"]
    missing_fields: list[ShortText] = Field(max_length=10)
    needs_clarification: bool
    clarification_question: Annotated[str, Field(max_length=300)] | None
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)
    transcript: Annotated[str, Field(max_length=500)] | None = None


WEEKDAYS = (
    ("monday", "തിങ്കൾ", "തിങ്കളാഴ്ച", "सोमवार"),
    ("tuesday", "ചൊവ്വ", "ചൊവ്വാഴ്ച", "मंगलवार"),
    ("wednesday", "ബുധൻ", "ബുധനാഴ്ച", "बुधवार"),
    ("thursday", "വ്യാഴം", "വ്യാഴാഴ്ച", "गुरुवार"),
    ("friday", "വെള്ളി", "വെള്ളിയാഴ്ച", "शुक्रवार"),
    ("saturday", "ശനി", "ശനിയാഴ്ച", "शनिवार"),
    ("sunday", "ഞായർ", "ഞായറാഴ്ച", "रविवार"),
)


def resolve_date(value: str, anchor: date) -> date | None:
    term = value.strip().casefold()
    if term in ("today", "ഇന്ന്", "आज"):
        return anchor
    if term in ("tomorrow", "നാളെ", "कल"):
        return anchor + timedelta(days=1)
    if term in ("day after tomorrow", "overmorrow", "परसों", "മറ്റന്നാൾ"):
        return anchor + timedelta(days=2)
    next_prefix = False
    if term.startswith("next "):
        next_prefix = True
        term = term.removeprefix("next ").strip()
    for index, words in enumerate(WEEKDAYS):
        if term in words:
            delta = (index - anchor.weekday()) % 7
            if next_prefix and delta == 0:
                delta = 7
            return anchor + timedelta(days=delta)
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", term):
        try:
            return date.fromisoformat(term)
        except ValueError:
            pass
    return None


def resolve_time(value: str | None) -> time:
    """Parse a preferred time string in English/Hindi/Malayalam into a local IST time."""
    default = time(6, 0)
    if not value:
        return default
    raw = value.strip().casefold()
    # Explicit HH:MM or H(:MM)? am/pm
    match = re.search(r"\b([0-2]?[0-9])(?::([0-5][0-9]))?\s*(a\.?m\.?|p\.?m\.?|बजे)?\b", raw)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        suffix = (match.group(3) or "").replace(".", "")
        if suffix == "pm" and 1 <= hour <= 11:
            hour += 12
        elif suffix == "am" and hour == 12:
            hour = 0
        elif suffix in ("", "बजे") and any(w in raw for w in ("afternoon", "evening", "night", "दोपहर", "शाम", "रात", "ഉച്ച", "വൈകുന്നേരം", "രാത്രി")):
            if 1 <= hour <= 11:
                hour += 12
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return time(hour, minute)
    if any(w in raw for w in ("early morning", "dawn", "सुबह जल्दी", "पुലർച്ചെ")):
        return time(6, 0)
    if any(w in raw for w in ("morning", "सुबह", "രാവിലെ")):
        return time(8, 0)
    if any(w in raw for w in ("noon", "midday", "afternoon", "दोपहर", "ഉച്ച")):
        return time(13, 0)
    if any(w in raw for w in ("evening", "शाम", "വൈകുന്നേരം")):
        return time(16, 0)
    if any(w in raw for w in ("night", "रात", "രാത്രി")):
        return time(19, 0)
    return default


def format_duration(minutes: int) -> str:
    if minutes >= 1440 and minutes % 1440 == 0:
        days = minutes // 1440
        return f"{days} day" if days == 1 else f"{days} days"
    if minutes >= 60 and minutes % 60 == 0:
        hours = minutes // 60
        return f"{hours} hr" if hours == 1 else f"{hours} hrs"
    if minutes >= 60:
        hours, rem = divmod(minutes, 60)
        return f"{hours}h {rem}m"
    return f"{minutes} min"
