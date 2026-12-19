"""Only normalize the sender in a verified Meta event."""
import re

import phonenumbers


def normalize_phone(raw: str) -> str:
    # Meta sends a complete international number, commonly without the +.
    if not isinstance(raw, str) or not re.fullmatch(r"\+?[1-9][0-9]{7,14}", raw):
        raise ValueError("Invalid WhatsApp sender")
    canonical = "+" + raw.removeprefix("+")
    try:
        parsed = phonenumbers.parse(canonical, None)
    except phonenumbers.NumberParseException:
        raise ValueError("Invalid WhatsApp sender") from None
    if (not phonenumbers.is_valid_number(parsed)
            or phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164) != canonical):
        raise ValueError("Invalid WhatsApp sender")
    return canonical


def mask_phone(phone: str) -> str:
    return "***" + phone[-4:] if len(phone) >= 8 else "***"
