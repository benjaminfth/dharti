"""C01 offline inspection. Never imports a transport, reads a database or grants permission."""
import os
from datetime import datetime
from decimal import Decimal

from .booking import booking_text
from .phone import normalize_phone


def notice_example():
    rate = Decimal("1000.00")
    return {
        "id": 8, "request": 41, "kind": "booking", "state": "pending",
        "recipient_hint": "***41",
        "body": booking_text(
            name="राम", start=datetime.fromisoformat("2027-06-12T06:00:00+05:30"),
            service="rotavator", rate=rate, reference=41,
        ),
    }


def inspect_access(env):
    """Only report whether settings exist. Credentials alone prove no eligibility."""
    groups = {
        "Twilio sandbox": ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_WHATSAPP_FROM"),
        "Meta runtime": ("WA_PHONE_ID", "WA_GRAPH_VERSION", "WA_ACCESS_TOKEN"),
        "Meta alternate names": (
            "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_API_VERSION", "WHATSAPP_ACCESS_TOKEN",
        ),
    }
    report = {}
    for provider, keys in groups.items():
        missing = [key for key in keys if not env.get(key, "").strip()]
        report[provider] = "missing " + ", ".join(missing) if missing else "present, unverified"

    try:
        normalize_phone(env.get("DEMO_PHONE", ""))
    except ValueError:
        report["Demo allowlist"] = "missing or invalid"
    else:
        report["Demo allowlist"] = "number configured, membership unverified"
    report["Consent, join and window"] = "require fresh private confirmation"
    report["Delivery"] = "blocked in C01"
    return report


if __name__ == "__main__":
    for name, result in inspect_access(os.environ).items():
        print(f"{name} — {result}")
    print("Synthetic notice only —", notice_example()["body"])
