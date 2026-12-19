"""Model output is untrusted. No sender identity is part of this schema."""
import re
from datetime import date, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

IST = ZoneInfo("Asia/Kolkata")
EQUIPMENT = frozenset({
    "tractor_rotavator", "seed_drill", "combine_harvester", "straw_reaper", "small_tools",
})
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
    for index, words in enumerate(WEEKDAYS):
        if term in words:
            return anchor + timedelta(days=(index - anchor.weekday()) % 7)
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", term):
        try:
            return date.fromisoformat(term)
        except ValueError:
            pass
    return None
