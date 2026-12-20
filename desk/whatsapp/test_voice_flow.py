"""End-to-end PostgreSQL tests for the WhatsApp voice-to-booking workflow."""
import hmac
import json
import os
import time
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch

from django.contrib.auth.models import Group, User
from django.test import TransactionTestCase

from desk.models import (
    Business, EquipmentType, Event, Farmer, Gate, Notice, Plot, Request,
    Resource, Slot, Village, WhatsAppConversation, WhatsAppEvent,
    WhatsAppProcessedMessage,
)
from field.models import Machine
from .django_adapter import DjangoBusinessAdapter
from .django_store import DjangoConversationStore
from .processor import MessageProcessor
from .schemas import IST, GeminiExtraction
from .worker import handle_event

ACCOUNT = "1234567890"
SECRET = "test-app-secret"
PHONE_DIGITS = "919876543210"
PHONE = "+" + PHONE_DIGITS


def signed_payload(message_id, msg_type, content, *, phone=PHONE_DIGITS, ts=None):
    stamp = str(int(ts if ts is not None else time.time()))
    value = {
        "metadata": {"phone_number_id": ACCOUNT},
        "messages": [{"id": message_id, "from": phone, "type": msg_type, "timestamp": stamp,
                      msg_type: content}],
    }
    body = json.dumps({"object": "whatsapp_business_account", "entry": [
        {"changes": [{"field": "messages", "value": value}]}]}).encode()
    sig = "sha256=" + hmac.digest(SECRET.encode(), body, "sha256").hex()
    return body, sig


def make_extraction(*, intent="booking", language="en", confidence=0.95,
                    needs_clarification=False, farmer=None, request=None, transcript=None):
    return GeminiExtraction.model_validate_json(json.dumps({
        "farmer": {"name": None, "village": None, "field_acres": None, **(farmer or {})},
        "request": {
            "equipment_type": None, "booking_date": None, "preferred_time": None,
            "duration_minutes": None, "tool_subtype": None, "crop_type": None,
            "additional_notes": None, **(request or {}),
        },
        "intent": intent,
        "language": language,
        "missing_fields": [],
        "needs_clarification": needs_clarification,
        "clarification_question": None,
        "confidence": confidence,
        "transcript": transcript,
    }))


@patch.dict(os.environ, {
    "WA_PHONE_ID": ACCOUNT,
    "WA_APP_SECRET": SECRET,
    "WA_VERIFY_TOKEN": "verify",
    "WA_ACCESS_TOKEN": "token",
    "WA_GRAPH_VERSION": "v21.0",
    "WA_ALLOWED_PHONES": PHONE,
    "GEMINI_API_KEY": "fake",
    "GEMINI_MODEL": "test-model",
    "GEMINI_MIN_CONFIDENCE": "0.55",
    "WHATSAPP_CONVERSATION_STORE": "desk.whatsapp.django_store.DjangoConversationStore",
    "WHATSAPP_BUSINESS_ADAPTER": "desk.whatsapp.django_adapter.DjangoBusinessAdapter",
})
class VoiceToBookingFlowTests(TransactionTestCase):
    def setUp(self):
        Gate.objects.get_or_create(pk=1, defaults={"label": "main"})
        Business.objects.get_or_create(pk=1)
        self.owner_group, _ = Group.objects.get_or_create(name="O")
        self.op_group, _ = Group.objects.get_or_create(name="F")
        self.owner = User.objects.create_user(username="owner_wa", password="password-123456")
        self.owner.groups.add(self.owner_group)
        self.operator = User.objects.create_user(username="op_wa", password="password-123456")
        self.operator.groups.add(self.op_group)

        for idx, code in enumerate(("tractor", "rotavator", "drill", "combine", "reaper", "tool"), 1):
            EquipmentType.objects.get_or_create(
                code=code,
                defaults={
                    "name": code.title(),
                    "behavior": code,
                    "position": idx,
                    "active": True,
                    "bookable": code != "tractor",
                    "requires_tractor": code in ("rotavator", "drill"),
                    "requires_operator": code not in ("tractor", "tool"),
                },
            )
        self.tractor = Resource.objects.create(code="T01", kind="tractor", equipment_type_id="tractor")
        self.rotavator = Resource.objects.create(code="R01", kind="rotavator", equipment_type_id="rotavator")
        self.op_res = Resource.objects.create(code="OP01", kind="operator", operator=self.operator)
        self.sprayer = Resource.objects.create(code="SPR01", kind="tool", equipment_type_id="tool")
        Machine.objects.get_or_create(resource=self.tractor)

        self.village = Village.objects.create(district="Indore", name="Simrol", factor=Decimal("0.25"))
        self.farmer = Farmer.objects.create(name="Ram", phone=PHONE, village=self.village)
        self.plot = Plot.objects.create(
            farmer=self.farmer, village=self.village, label="North Field",
            original=Decimal("4"), unit="acre", factor=Decimal("1"), acres=Decimal("4"),
        )
        self.sent_messages = []

    def _submit_stub(self, claim):
        self.sent_messages.append(claim)
        return "accepted", f"wamid.out.{len(self.sent_messages)}"

    def _webhook(self, message_id, msg_type, content, *, phone=PHONE_DIGITS, ts=None):
        body, sig = signed_payload(message_id, msg_type, content, phone=phone, ts=ts)
        resp = self.client.post("/whatsapp/webhook/", body, "application/json",
                                HTTP_X_HUB_SIGNATURE_256=sig)
        self.assertEqual(resp.status_code, 200)
        return WhatsAppEvent.objects.get(account=ACCOUNT, message_id=message_id, kind="incoming")

    def _run(self, wa_event, *, gemini_result=None, audio_bytes=(b"OggS-audio", "audio/ogg")):
        gemini = Mock()
        gemini.extract.return_value = gemini_result
        media = Mock(return_value=audio_bytes)
        processor = MessageProcessor(
            DjangoConversationStore(),
            DjangoBusinessAdapter(),
            gemini=gemini,
            media=media,
        )
        return handle_event(wa_event, processor=processor, submit_fn=self._submit_stub), gemini, media

    def test_full_voice_summary_correction_confirm_and_double_booking_block(self):
        tomorrow = (datetime.now(IST).date() + timedelta(days=1)).isoformat()

        # 1. Farmer sends a voice message requesting rotavator tomorrow 9 AM for 3 hours.
        ev1 = self._webhook("wamid.in.1", "audio", {"id": "9001"})
        status, gemini, media = self._run(
            ev1,
            gemini_result=make_extraction(
                language="en",
                request={
                    "equipment_type": "tractor_rotavator",
                    "booking_date": "tomorrow",
                    "preferred_time": "9 AM",
                    "duration_minutes": 180,
                    "crop_type": "soybean",
                },
                transcript="I need a tractor and rotavator tomorrow at 9 AM for 3 hours for soybean",
            ),
        )
        self.assertEqual(status, "done")
        media.assert_called_once_with("9001", ACCOUNT)
        gemini.extract.assert_called_once()
        # No booking created before explicit confirmation!
        self.assertEqual(Request.objects.count(), 0)
        self.assertEqual(Slot.objects.count(), 0)
        self.assertIn("Please confirm your booking request", self.sent_messages[-1]["body"])
        self.assertIn("09:00 IST", self.sent_messages[-1]["body"])
        self.assertIn("3 hrs", self.sent_messages[-1]["body"])
        self.assertIn("1000.00", self.sent_messages[-1]["body"])

        # Duplicate webhook replay is ignored and sends no duplicate reply!
        count_before = len(self.sent_messages)
        dup_status, dup_gemini, dup_media = self._run(ev1, gemini_result=make_extraction())
        self.assertEqual(dup_status, "duplicate")
        self.assertEqual(len(self.sent_messages), count_before)
        dup_gemini.extract.assert_not_called()
        dup_media.assert_not_called()

        # 2. Farmer sends a correction voice message: change time to 10 AM and duration to 4 hours.
        ev2 = self._webhook("wamid.in.2", "audio", {"id": "9002"})
        status, _, _ = self._run(
            ev2,
            gemini_result=make_extraction(
                request={"preferred_time": "10 AM", "duration_minutes": 240},
                transcript="Make it 10 AM for 4 hours instead",
            ),
        )
        self.assertEqual(status, "done")
        self.assertEqual(Request.objects.count(), 0)
        self.assertIn("10:00 IST", self.sent_messages[-1]["body"])
        self.assertIn("4 hrs", self.sent_messages[-1]["body"])
        self.assertIn(tomorrow, self.sent_messages[-1]["body"])

        # 3. Farmer replies YES -> atomic booking + slots + notice + confirmation!
        ev3 = self._webhook("wamid.in.3", "text", {"body": "YES"})
        status, gemini_yes, _ = self._run(ev3)
        self.assertEqual(status, "done")
        gemini_yes.extract.assert_not_called()  # Explicit YES skips Gemini call!
        self.assertEqual(Request.objects.count(), 1)
        req = Request.objects.get()
        self.assertEqual(req.state, "reserved")
        self.assertEqual(req.service, "rotavator")
        self.assertEqual(req.duration, 240)
        self.assertEqual(req.travel, 30)
        self.assertEqual(req.farmer, self.farmer)
        self.assertEqual(req.plot, self.plot)
        self.assertEqual(req.rate, Decimal("1000.00"))
        self.assertEqual(Slot.objects.filter(request=req, released=None).count(), 3)
        self.assertEqual(Event.objects.filter(action="wa_create_booking").count(), 1)
        self.assertIn(f"#{req.pk}", self.sent_messages[-1]["body"])
        self.assertIn("Booking confirmed!", self.sent_messages[-1]["body"])

        # Booking confirmation notice suppressed so /messages/ won't send a duplicate!
        self.assertEqual(Notice.objects.filter(request=req, kind="confirmation", state="suppressed").count(), 1)
        self.assertEqual(Notice.objects.filter(request=req, kind="reply", sid="wamid.out.3").count(), 1)

        # 4. Attempt overlapping voice booking on same machine/time -> blocked with alternatives!
        ev4 = self._webhook("wamid.in.4", "audio", {"id": "9004"})
        status, _, _ = self._run(
            ev4,
            gemini_result=make_extraction(
                request={
                    "equipment_type": "tractor_rotavator",
                    "booking_date": "tomorrow",
                    "preferred_time": "11 AM",
                    "duration_minutes": 120,
                },
            ),
        )
        self.assertEqual(status, "done")
        self.assertEqual(Request.objects.count(), 1)
        reply = self.sent_messages[-1]["body"]
        self.assertIn("already booked", reply.casefold())
        self.assertIn("Available alternatives:", reply)

    def test_race_condition_overlap_caught_at_confirmation(self):
        tomorrow = datetime.now(IST).date() + timedelta(days=1)

        # Step 1: Voice message passes initial availability check.
        ev1 = self._webhook("wamid.race.1", "audio", {"id": "9101"})
        self._run(
            ev1,
            gemini_result=make_extraction(
                request={
                    "equipment_type": "tractor_rotavator",
                    "booking_date": tomorrow.isoformat(),
                    "preferred_time": "9 AM",
                    "duration_minutes": 120,
                }
            ),
        )
        self.assertIn("Please confirm", self.sent_messages[-1]["body"])

        # Step 2: Another dispatcher reserves the exact same tractor in between!
        other_start = datetime.combine(tomorrow, datetime.min.time(), tzinfo=IST).replace(hour=9)
        other_req = Request.objects.create(
            phone="+919999900001", channel="call", farmer=self.farmer, plot=self.plot,
            crop="wheat", service="rotavator", desired=other_start,
            latest=other_start + timedelta(hours=6), duration=120, travel=30,
            rate=Decimal("1000.00"), state="reserved", version=2,
        )
        Slot.objects.create(
            resource=self.tractor, request=other_req,
            start=other_start - timedelta(minutes=30),
            end=other_start + timedelta(minutes=120),
            reason="booking",
        )

        # Step 3: Farmer replies YES -> atomic re-check blocks double booking!
        ev2 = self._webhook("wamid.race.2", "text", {"body": "YES"})
        self._run(ev2)
        self.assertEqual(Request.objects.count(), 1)  # Still only dispatcher's booking!
        self.assertIn("already booked", self.sent_messages[-1]["body"].casefold())
        self.assertIn("Available alternatives:", self.sent_messages[-1]["body"])

    def test_unclear_audio_and_cancel_create_no_bookings(self):
        ev1 = self._webhook("wamid.unclear.1", "audio", {"id": "9201"})
        status, _, _ = self._run(
            ev1,
            gemini_result=make_extraction(confidence=0.25, needs_clarification=True),
        )
        self.assertEqual(status, "done")
        self.assertEqual(Request.objects.count(), 0)
        self.assertIn("repeat", self.sent_messages[-1]["body"].casefold())

        # Good voice message followed by NO cancels cleanly.
        ev2 = self._webhook("wamid.unclear.2", "audio", {"id": "9202"})
        self._run(
            ev2,
            gemini_result=make_extraction(
                request={"equipment_type": "small_tools", "tool_subtype": "SPR", "booking_date": "tomorrow"}
            ),
        )
        self.assertIn("Please confirm", self.sent_messages[-1]["body"])
        ev3 = self._webhook("wamid.unclear.3", "text", {"body": "NO"})
        self._run(ev3)
        self.assertEqual(Request.objects.count(), 0)
        self.assertIn("cancelled", self.sent_messages[-1]["body"].casefold())

    def test_stop_opt_out_blocks_processing_and_reply(self):
        self._webhook("wamid.stop.1", "text", {"body": "STOP"})
        ev = self._webhook("wamid.stop.2", "audio", {"id": "9301"})
        status, gemini, media = self._run(ev, gemini_result=make_extraction())
        self.assertEqual(status, "blocked")
        gemini.extract.assert_not_called()
        media.assert_not_called()
        self.assertEqual(len(self.sent_messages), 0)
        self.assertFalse(WhatsAppProcessedMessage.objects.filter(message_id="wamid.stop.2").exists())

    def test_registered_9645497988_welcome_unrelated_voice_and_no_interrupt(self):
        target_digits = "919645497988"
        target_phone = "+" + target_digits
        farmer = Farmer.objects.create(name="Test Farmer", phone=target_phone, village=self.village)
        Plot.objects.create(
            farmer=farmer, village=self.village, label="Home Plot",
            original=Decimal("2"), unit="acre", factor=Decimal("1"), acres=Decimal("2"),
        )
        with patch.dict(os.environ, {"WA_ALLOWED_PHONES": target_phone}):
            # 1. Greeting "Hi" -> instant welcome message with services & voice instructions (no Gemini, no booking).
            ev_hi = self._webhook("wamid.9645.hi", "text", {"body": "Hi"}, phone=target_digits)
            status, gemini_hi, _ = self._run(ev_hi)
            self.assertEqual(status, "done")
            gemini_hi.extract.assert_not_called()
            welcome = self.sent_messages[-1]["body"]
            self.assertIn("Welcome to Dharti Farmer Services", welcome)
            self.assertIn("voice message", welcome.casefold())
            self.assertIn("Tractor + Rotavator", welcome)
            self.assertEqual(Request.objects.count(), 0)

            # 2. Hindi greeting "नमस्ते" -> Hindi welcome message (no Gemini, no booking).
            ev_namaste = self._webhook("wamid.9645.namaste", "text", {"body": "नमस्ते"}, phone=target_digits)
            status, gemini_nam, _ = self._run(ev_namaste)
            self.assertEqual(status, "done")
            gemini_nam.extract.assert_not_called()
            self.assertIn("स्वागत", self.sent_messages[-1]["body"])
            self.assertEqual(Request.objects.count(), 0)

            # 3. Unrelated message -> replies with welcome/help, creates NO booking!
            ev_other = self._webhook("wamid.9645.other", "text", {"body": "What is the weather tomorrow?"}, phone=target_digits)
            status, _, _ = self._run(
                ev_other,
                gemini_result=make_extraction(intent="general_question", language="en"),
            )
            self.assertEqual(status, "done")
            self.assertIn("Welcome to Dharti Farmer Services", self.sent_messages[-1]["body"])
            self.assertEqual(Request.objects.count(), 0)

            # 4. Voice message -> extracts, checks availability, asks for confirmation (NO booking yet!).
            ev_voice = self._webhook("wamid.9645.voice", "audio", {"id": "964501"}, phone=target_digits)
            status, gem_v, med_v = self._run(
                ev_voice,
                gemini_result=make_extraction(
                    language="en",
                    request={
                        "equipment_type": "tractor_rotavator",
                        "booking_date": "tomorrow",
                        "preferred_time": "9 AM",
                        "duration_minutes": 180,
                        "crop_type": "wheat",
                    },
                    transcript="Book a tractor and rotavator tomorrow morning at 9 for 3 hours",
                ),
            )
            self.assertEqual(status, "done")
            med_v.assert_called_once_with("964501", ACCOUNT)
            gem_v.extract.assert_called_once()
            self.assertEqual(Request.objects.count(), 0)
            self.assertIn("Please confirm your booking request", self.sent_messages[-1]["body"])

            # 5. Sending "Hello" mid-confirmation does NOT wipe or interrupt the pending booking!
            ev_mid_hi = self._webhook("wamid.9645.midhi", "text", {"body": "Hello"}, phone=target_digits)
            status, gem_mid, _ = self._run(ev_mid_hi)
            self.assertEqual(status, "done")
            gem_mid.extract.assert_not_called()
            self.assertIn("pending request in progress", self.sent_messages[-1]["body"].casefold())
            self.assertEqual(Request.objects.count(), 0)

            # 6. Replying "YES" completes availability re-check, creates booking, sends confirmation!
            ev_yes = self._webhook("wamid.9645.yes", "text", {"body": "YES"}, phone=target_digits)
            status, _, _ = self._run(ev_yes)
            self.assertEqual(status, "done")
            self.assertEqual(Request.objects.count(), 1)
            req = Request.objects.get()
            self.assertEqual(req.farmer, farmer)
            self.assertEqual(req.state, "reserved")
            self.assertEqual(Slot.objects.filter(request=req, released=None).count(), 3)
            self.assertIn(f"#{req.pk}", self.sent_messages[-1]["body"])
            self.assertIn("Booking confirmed!", self.sent_messages[-1]["body"])

    def test_new_farmer_from_unlisted_village_registers_and_books(self):
        drill = Resource.objects.create(code="D01", kind="drill", equipment_type_id="drill")
        target_digits = "919645497988"
        target_phone = "+" + target_digits
        with patch.dict(os.environ, {"WA_ALLOWED_PHONES": target_phone}):
            # Voice message from brand new farmer in "Aluva" (not pre-seeded)
            ev1 = self._webhook("wamid.aluva.1", "audio", {"id": "964599"}, phone=target_digits)
            status, _, _ = self._run(
                ev1,
                gemini_result=make_extraction(
                    language="en",
                    farmer={"name": "Arun", "village": "Aluva", "field_acres": 2.0},
                    request={
                        "equipment_type": "seed_drill",
                        "booking_date": "tomorrow",
                        "preferred_time": "morning",
                        "crop_type": "wheat",
                    },
                    transcript="My name is Arun from Aluva. I need a seed drill tomorrow morning for two acres of wheat.",
                ),
            )
            self.assertEqual(status, "done")
            self.assertIn("Register with these details", self.sent_messages[-1]["body"])
            self.assertEqual(Farmer.objects.filter(phone=target_phone).count(), 0)
            self.assertEqual(Request.objects.count(), 0)

            # First YES -> registers farmer + new village (acres-only) + plot, then asks to confirm booking!
            ev2 = self._webhook("wamid.aluva.2", "text", {"body": "Yes"}, phone=target_digits)
            status, _, _ = self._run(ev2)
            self.assertEqual(status, "done")
            self.assertTrue(Village.objects.filter(name="Aluva", factor__isnull=True).exists())
            self.assertTrue(Farmer.objects.filter(phone=target_phone, name="Arun").exists())
            self.assertEqual(Request.objects.count(), 0)
            self.assertIn("Please confirm your booking request", self.sent_messages[-1]["body"])
            self.assertIn("Seed Drill", self.sent_messages[-1]["body"])

            # Second YES -> reserves tractor + drill + operator and confirms!
            ev3 = self._webhook("wamid.aluva.3", "text", {"body": "YES"}, phone=target_digits)
            status, _, _ = self._run(ev3)
            self.assertEqual(status, "done")
            self.assertEqual(Request.objects.count(), 1)
            req = Request.objects.get()
            self.assertEqual(req.service, "drill")
            self.assertEqual(req.state, "reserved")
            self.assertEqual(Slot.objects.filter(request=req, released=None).count(), 3)
            self.assertIn("Booking confirmed!", self.sent_messages[-1]["body"])
