"""C01 offline inspection. Never imports a transport, reads a database or grants permission."""
import os
from decimal import Decimal

from .phone import normalize_phone


def notice_example():
    rate = Decimal("1000.00")
    return {
        "id": 8, "request": 41, "kind": "booking", "state": "pending",
        "recipient_hint": "***41",
        "body": (
            "राम जी, आपकी बुकिंग पक्की है। ट्रैक्टर और रोटावेटर, "
            "12 जून 2027, सुबह 6 बजे (भारतीय समय)। "
            f"दर ₹{rate:,.0f} प्रति घंटा। संदर्भ 41।"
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
