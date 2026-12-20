"""The implementations of storage, identity and reservations belong to desk."""
from collections.abc import Callable, Collection
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol

from pydantic import Field

from .schemas import Acres, FarmerFields, RequestFields, ShortText, StrictModel


class Profile(StrictModel):
    farmer_id: ShortText
    name: ShortText
    village: ShortText
    field_acres: Acres | None


class Registration(StrictModel):
    phone_number: str
    name: ShortText
    village: ShortText
    field_acres: Acres | None
    replay_key: str


class Booking(StrictModel):
    farmer_id: ShortText
    phone_number: str
    equipment_type: ShortText
    booking_date: str
    preferred_time: ShortText | None
    duration_minutes: int | None = None
    tool_subtype: Literal["SPR", "PMP"] | None = None
    field_acres: Acres | None = None
    crop_type: ShortText | None
    additional_notes: str | None
    replay_key: str


class WriteResult(StrictModel):
    success: bool
    reference: ShortText | None = None
    reason: Literal["unavailable", "review"] | None = None
    suggestion: str | None = None
    details: dict[str, Any] | None = None


class ReviewRequired(Exception):
    """Ambiguous binding or another business rule needs staff intervention."""


class BusinessServiceContract(Protocol):
    def find_farmer_by_phone(self, phone_number: str) -> str | None: ...
    def get_farmer_details(self, farmer_id: str) -> Profile: ...
    def get_equipment_choices(self) -> Collection[str]: ...
    def register_farmer(self, data: Registration) -> WriteResult: ...
    def create_booking(self, data: Booking) -> WriteResult: ...


class Session(StrictModel):
    state: Literal[
        "checking_farmer", "new_farmer", "awaiting_name", "awaiting_village",
        "awaiting_optional_acreage", "awaiting_booking_details",
        "awaiting_farmer_confirmation", "awaiting_booking_confirmation",
        "registered", "processing_booking", "human_handoff",
    ] = "checking_farmer"
    language: Literal["en", "ml", "hi"] = "en"
    farmer_id: ShortText | None = None
    farmer: FarmerFields = Field(default_factory=lambda: FarmerFields(
        name=None, village=None, field_acres=None))
    request: RequestFields = Field(default_factory=lambda: RequestFields(
        equipment_type=None, booking_date=None, preferred_time=None,
        duration_minutes=None, tool_subtype=None, crop_type=None,
        additional_notes=None))
    wants_booking: bool = False
    skipped_acres: bool = False


@dataclass(frozen=True)
class Incoming:
    account: str
    message_id: str
    phone_number: str
    sent_at: datetime
    text: str | None
    media_id: str | None

    def key(self, action: str) -> str:
        return f"wa:{self.account}:{self.message_id}:{action}"


@dataclass(frozen=True)
class Claim:
    token: str
    session: Session


@dataclass(frozen=True)
class Decision:
    session: Session
    reply: str | None
    error: str | None = None


class ConversationStore(Protocol):
    def claim(self, incoming: Incoming) -> Claim | Literal["duplicate", "busy", "blocked"]:
        """Reserve and log once, check consent and return after commit."""
        ...

    def finish(self, claim: Claim, transition: Callable[[], Decision]) -> str:
        """Recheck ownership/version, run transition and commit state + reply atomically."""
        ...
