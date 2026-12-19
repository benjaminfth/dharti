from unittest import TestCase
from unittest.mock import patch

from .readiness import inspect_access, notice_example


class ReadinessTests(TestCase):
    def test_missing_config_keeps_delivery_blocked(self):
        for phone in ("", "invalid", "123"):
            report = inspect_access({"DEMO_PHONE": phone})
            self.assertEqual(report["Demo allowlist"], "missing or invalid")
            self.assertIn("TWILIO_AUTH_TOKEN", report["Twilio sandbox"])
            self.assertEqual(report["Delivery"], "blocked in C01")

    @patch("desk.whatsapp.cloud.submit", side_effect=AssertionError("No C01 sends"))
    def test_repeated_checks_do_not_disclose_or_dispatch(self, submit):
        env = dict.fromkeys(
            ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_WHATSAPP_FROM",
             "WA_PHONE_ID", "WA_ACCESS_TOKEN", "WA_GRAPH_VERSION"), "private-test-value")
        env["DEMO_PHONE"] = "+12025550123"
        report = inspect_access(env)
        self.assertEqual(report, inspect_access(env))
        self.assertNotIn("private-test-value", str(report))
        self.assertNotIn(env["DEMO_PHONE"], str(report))
        self.assertEqual(report["Twilio sandbox"], "present, unverified")
        self.assertEqual(report["Delivery"], "blocked in C01")
        self.assertEqual(notice_example(), notice_example())
        submit.assert_not_called()

    def test_notice_is_masked_and_pending(self):
        notice = notice_example()
        self.assertEqual((notice["id"], notice["request"], notice["state"]), (8, 41, "pending"))
        self.assertEqual(notice["recipient_hint"], "***41")
        for text in ("राम", "ट्रैक्टर और रोटावेटर", "12 जून 2027", "सुबह 6 बजे",
                     "भारतीय समय", "₹1,000 प्रति घंटा", "संदर्भ 41"):
            self.assertIn(text, notice["body"])
