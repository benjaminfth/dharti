"""Run real extraction validation and state transitions with synthetic owner services."""
import json
import os
from datetime import date, datetime
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch

from .contracts import Claim, Profile, ReviewRequired, Session, WriteResult
from .gemini_service import GeminiAudioService
from .phone import mask_phone, normalize_phone
from .processor import MessageProcessor, process_event
from .schemas import IST, GeminiExtraction, resolve_date

PHONE = "+12025550123"
TODAY = date(2026, 12, 19)
STAMP = str(int(datetime(2026, 12, 19, 0, 5, tzinfo=IST).timestamp()))
BOOK = {"equipment_type": "seed_drill", "booking_date": "tomorrow"}


def event(mid="one", text=None):
    item = {"type": "audio", "id": "123"} if text is None else {"type": "text", "body": text}
    return SimpleNamespace(account="12", kind="incoming", message_id=mid,
                           payload={"from": PHONE[1:], "timestamp": STAMP, **item})


def extraction(intent="booking", *, farmer=None, request=None, **extra):
    return json.dumps({
        "farmer": {"name": None, "village": None, "field_acres": None, **(farmer or {})},
        "request": {"equipment_type": None, "booking_date": None, "preferred_time": None,
                    "crop_type": None, "additional_notes": None, **(request or {})},
        "intent": intent, "language": "en", "missing_fields": [], "needs_clarification": False,
        "clarification_question": None, "confidence": 0.93, **extra,
    })


class FakeStore:
    def __init__(self):
        self.session = Session()
        self.inbox = {}
        self.results = []

    def claim(self, incoming):
        key = incoming.key("turn")
        if key in self.inbox:
            return "duplicate"
        self.inbox[key] = incoming
        return Claim(key, self.session.model_copy(deep=True))

    def finish(self, claim, transition):
        result = transition()
        self.session = Session.model_validate_json(result.session.model_dump_json())
        self.results.append(result)
        return "needs_handoff" if result.error else "done"


class FakeBusiness:
    def __init__(self):
        self.farmer_id = None
        self.registrations = []
        self.bookings = []
        self.catalog = ["seed_drill", "small_tools"]
        self.lookup = []

    def find_farmer_by_phone(self, number):
        self.lookup.append(number)
        return self.farmer_id

    def get_farmer_details(self, key):
        return Profile(farmer_id=key, name="Demo", village="Demo village", field_acres=4)

    def get_equipment_choices(self):
        return self.catalog

    def register_farmer(self, data):
        self.registrations.append(data)
        self.farmer_id = "F1"
        return WriteResult(success=True, reference="F1")

    def create_booking(self, data):
        if any(b.booking_date == data.booking_date for b in self.bookings):
            return WriteResult(success=False, reason="unavailable")
        self.bookings.append(data)
        return WriteResult(success=True, reference="B1")


@patch.dict(os.environ, WA_PHONE_ID="12", GEMINI_API_KEY="fake", GEMINI_MODEL="test-model",
            GEMINI_MAX_RETRIES="2", GEMINI_MIN_CONFIDENCE="0.55")
class AgentTests(TestCase):
    def setUp(self):
        self.business = FakeBusiness()
        self.store = FakeStore()
        self.factory = MagicMock()
        self.generate = self.factory.return_value.__enter__.return_value.models.generate_content
        self.sleep = Mock()
        self.media = Mock(return_value=(b"OggS-test-opus", "audio/ogg"))
        self.processor = MessageProcessor(
            self.store, self.business, media=self.media, today=lambda: TODAY,
            gemini=GeminiAudioService(client_factory=self.factory, sleep=self.sleep),
        )

    def send(self, raw=None, text=None):
        self.generate.return_value.text = raw
        self.processor.process_message(event(str(len(self.store.results)), text))
        return self.store.results[-1]

    def test_existing_voice_requires_confirmation_and_identity_isolation(self):
        self.business.farmer_id = "F1"
        summary = self.send(extraction(request={**BOOK, "id": "attacker"}, language="ml",
                                       farmer={"name": "Other", "phone": "spoof"},
                                       sender_phone_number="spoof", wa_id="spoof"))
        self.assertEqual(self.business.lookup, [PHONE])
        self.assertFalse(self.business.registrations)
        # Never book before explicit YES.
        self.assertFalse(self.business.bookings)
        self.assertEqual(summary.session.state, "awaiting_booking_confirmation")
        self.assertIn("YES", summary.reply)
        self.media.assert_called_once_with("123", "12")
        kwargs = self.generate.call_args.kwargs
        self.assertEqual(kwargs["contents"][0].inline_data.data, b"OggS-test-opus")
        self.assertEqual(kwargs["contents"][0].inline_data.mime_type, "audio/ogg")
        self.assertEqual(kwargs["config"].response_mime_type, "application/json")
        self.assertEqual(self.factory.call_args.kwargs["http_options"].timeout, 30000)

        confirmed = self.send(text="അതെ")
        booking, = self.business.bookings
        self.assertEqual((booking.farmer_id, booking.phone_number), ("F1", PHONE))
        self.assertEqual(booking.booking_date, "2026-12-20")
        self.assertIn("സ്ഥിരീകരിച്ചു", confirmed.reply)

    def test_correction_before_confirmation_reprompts_without_booking(self):
        self.business.farmer_id = "F1"
        self.send(extraction(request={**BOOK, "preferred_time": "9 AM", "duration_minutes": 120}))
        self.assertFalse(self.business.bookings)
        revised = self.send(extraction("booking", request={"preferred_time": "2 PM", "duration_minutes": 240}),
                            text="Make it 2 PM for 4 hours")
        self.assertFalse(self.business.bookings)
        self.assertEqual(revised.session.state, "awaiting_booking_confirmation")
        self.assertEqual(revised.session.request.preferred_time, "2 PM")
        self.assertEqual(revised.session.request.duration_minutes, 240)
        self.assertIn("14:00", revised.reply)
        self.assertIn("4 hrs", revised.reply)
        # Cancel draft without writing anything.
        cancelled = self.send(text="NO")
        self.assertFalse(self.business.bookings)
        self.assertEqual(cancelled.session.state, "registered")

    def test_new_voice_registration_retains_booking_after_skip_and_confirms_both(self):
        first = self.send(extraction(request=BOOK, language="hi"))
        self.assertEqual(first.session.state, "awaiting_name")
        self.assertIn("नाम", first.reply)
        self.assertEqual(self.send(extraction("unknown", farmer={"name": "Demo"}), "Demo")
                         .session.state, "awaiting_village")
        result = self.send(extraction("unknown", farmer={"village": "East"}), "East")
        self.assertEqual(result.session.state, "awaiting_optional_acreage")
        summary = self.send(text="അറിയില്ല")
        self.assertIn("East", summary.reply)
        self.assertEqual(summary.session.state, "awaiting_farmer_confirmation")
        self.assertFalse(self.business.registrations)
        # First YES confirms registration and asks for booking confirmation (FakeBusiness profile has 4 ac).
        reg_done = self.send(text="YES")
        self.assertEqual(len(self.business.registrations), 1)
        self.assertIsNone(self.business.registrations[0].field_acres)
        self.assertEqual(self.business.registrations[0].phone_number, PHONE)
        self.assertFalse(self.business.bookings)
        self.assertEqual(reg_done.session.state, "awaiting_booking_confirmation")
        self.assertIn("YES", reg_done.reply)
        # Second YES confirms the booking!
        result = self.send(text="YES")
        self.assertEqual(self.business.bookings[0].booking_date, "2026-12-20")
        self.assertIn("B1", result.reply)
        self.assertFalse(result.session.wants_booking)

    def test_numeric_acres_and_explicit_confirmation_only(self):
        self.send(extraction("registration", farmer={"name": "A", "village": "B"}))
        self.send(extraction("unknown", farmer={"field_acres": 2.75}), "2.75")
        self.send(extraction("registration", farmer={"name": "X"}), "maybe")
        self.assertFalse(self.business.registrations)
        self.send(text="हाँ")
        self.assertEqual(self.business.registrations[0].field_acres, 2.75)
        self.assertEqual(self.business.registrations[0].name, "A")
        self.assertFalse(self.business.bookings)

    def test_confirmation_denied_or_registration_failed(self):
        raw = extraction("registration_and_booking", request=BOOK,
                         farmer={"name": "A", "village": "B", "field_acres": 1})
        self.send(raw)
        self.send(text="NO")
        self.assertFalse(self.business.registrations)
        self.send(raw)
        self.business.register_farmer = Mock(return_value=WriteResult(success=False))
        result = self.send(text="YES")
        self.assertEqual(result.error, "registration_review")
        self.assertNotIn("complete", result.reply)
        self.assertFalse(self.business.bookings)

    def test_conflict_never_confirms_twice(self):
        self.business.farmer_id = "F1"
        self.send(extraction(request=BOOK))
        self.send(text="YES")
        self.assertEqual(len(self.business.bookings), 1)
        self.send(extraction(request=BOOK))
        result = self.send(text="YES")
        self.assertEqual(len(self.business.bookings), 1)
        self.assertIn("booked", result.reply.casefold())
        self.assertIsNone(result.session.request.booking_date)
        self.assertEqual(result.session.request.equipment_type, "seed_drill")

    def test_invalid_equipment_inactive_and_past_date(self):
        self.business.farmer_id = "F1"
        for invalid in ("rocket", "combine_harvester"):
            result = self.send(extraction(request={**BOOK, "equipment_type": invalid}))
            self.assertIsNone(result.session.request.equipment_type)
            self.assertIn("equipment", result.reply)
        for invalid in ("2026-12-18", "soon", "2026-02-30"):
            result = self.send(extraction(request={**BOOK, "booking_date": invalid}))
            self.assertIn("date", result.reply)
        self.assertFalse(self.business.bookings)

    def test_unclear_audio_discards_facts(self):
        for kw in ({"confidence": 0.1}, {"needs_clarification": True}):
            result = self.send(extraction(farmer={"name": "Guess"}, request=BOOK, **kw))
            self.assertIsNone(result.session.farmer.name)
            self.assertIsNone(result.session.request.booking_date)
            self.assertFalse(self.business.lookup)
            self.assertIn("repeat", result.reply)

    def test_replay_and_status(self):
        self.business.farmer_id = "F1"
        self.generate.return_value.text = extraction(request=BOOK)
        self.assertEqual(self.processor.process_message(event()), "done")
        self.assertEqual(self.processor.process_message(event()), "duplicate")
        status = event()
        status.kind = "status.read"
        self.assertEqual(self.processor.process_message(status), "ignored")
        # Still awaiting confirmation, zero bookings written!
        self.assertEqual(len(self.business.bookings), 0)
        self.assertEqual(len(self.store.results), 1)
        self.generate.assert_called_once()

    def test_timeout_then_takeover_pauses_automation(self):
        self.generate.side_effect = TimeoutError
        result = self.send()
        self.assertEqual(self.sleep.call_count, 2)
        self.assertEqual(result.error, "extraction_failed")
        self.assertEqual(result.session.state, "human_handoff")
        self.assertTrue(result.reply)
        self.assertIsNone(self.send().reply)
        self.assertEqual(self.generate.call_count, 3)
        self.assertEqual(self.media.call_count, 1)

    def test_malformed_json_needs_handoff(self):
        self.generate.return_value.text = "{"
        self.assertEqual(self.processor.process_message(event()), "needs_handoff")
        self.assertTrue(self.store.results[-1].reply)
        self.sleep.assert_not_called()

    def test_media_failure(self):
        self.media.side_effect = ValueError
        self.assertEqual(self.send().error, "media_failed")
        self.generate.assert_not_called()

    def test_ambiguous_sender_and_user_requested_staff(self):
        self.business.find_farmer_by_phone = Mock(side_effect=ReviewRequired)
        self.assertEqual(self.send(extraction(request=BOOK)).error, "business_review")
        self.assertFalse(self.business.bookings)
        self.store.session = Session()
        self.assertEqual(self.send(text="HUMAN").error, "requested")
        self.generate.assert_called_once()

    def test_rejects_wrong_account_before_claim(self):
        other = event()
        other.account = "999"
        with self.assertRaises(ValueError):
            self.processor.process_message(other)
        self.assertFalse(self.store.inbox)

    def test_store_declines_before_network(self):
        self.store.claim = Mock(return_value="blocked")
        self.assertEqual(self.processor.process_message(event()), "blocked")
        self.media.assert_not_called()
        self.generate.assert_not_called()

    def test_no_local_store_fallback(self):
        with patch.dict(os.environ, WHATSAPP_CONVERSATION_STORE=""):
            with self.assertRaises(RuntimeError):
                process_event(event())


class ValidationTests(TestCase):
    def test_sender(self):
        self.assertEqual(normalize_phone(PHONE[1:]), PHONE)
        self.assertEqual(mask_phone(PHONE), "***0123")
        for invalid in ("123", "09876543210", PHONE + "ext", "call " + PHONE, None):
            with self.assertRaises(ValueError):
                normalize_phone(invalid)

    def test_dates(self):
        for term in ("tomorrow", "നാളെ", "कल", "sunday", "ഞായർ", "रविवार", "2026-12-20"):
            self.assertEqual(resolve_date(term, TODAY), date(2026, 12, 20))
        for term in ("today", "ഇന്ന്", "आज"):
            self.assertEqual(resolve_date(term, TODAY), TODAY)
        self.assertEqual(resolve_date("day after tomorrow", TODAY), date(2026, 12, 21))
        self.assertEqual(resolve_date("परसों", TODAY), date(2026, 12, 21))

    def test_strict_schema(self):
        for raw in (extraction(farmer={"field_acres": -1}), extraction(confidence=2),
                    extraction(intent="admin"), extraction(success=True),
                    extraction(farmer={"field_acres": "three"})):
            with self.assertRaises(ValueError):
                GeminiExtraction.model_validate_json(raw)
