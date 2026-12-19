"""Server-side Hindi preview used by the booking outbox and the C01 fixture."""
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

MONTHS = ("जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून",
          "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर")
SERVICES = {
    "rotavator": ("ट्रैक्टर और रोटावेटर", "घंटा"),
    "drill": ("ट्रैक्टर और सीड ड्रिल", "एकड़"),
    "combine": ("कंबाइन हार्वेस्टर", "एकड़"),
    "reaper": ("स्ट्रॉ रीपर", "एकड़"),
    "tool": ("कृषि उपकरण", "दिन"),
}


def booking_text(*, name: str, start: datetime, service: str, rate: Decimal, reference: int):
    if (not name.strip() or not name.isprintable() or len(name) > 255
            or start.utcoffset() is None or service not in SERVICES
            or type(reference) is not int or reference < 1
            or not isinstance(rate, Decimal) or not rate.is_finite()
            or rate <= 0 or rate != rate.quantize(Decimal("0.01"))):
        raise ValueError("Invalid booking terms")
    local = start.astimezone(ZoneInfo("Asia/Kolkata"))
    period = ("सुबह" if 4 <= local.hour < 12 else "दोपहर" if 12 <= local.hour < 16
              else "शाम" if 16 <= local.hour < 20 else "रात")
    clock = str(local.hour % 12 or 12)
    if local.minute:
        clock += f":{local.minute:02d}"
    label, unit = SERVICES[service]
    amount = f"{rate:,.2f}".removesuffix(".00")
    return (
        f"{name.strip()} जी, आपकी बुकिंग पक्की है। {label}, "
        f"{local.day} {MONTHS[local.month-1]} {local.year}, {period} {clock} बजे (भारतीय समय)। "
        f"दर ₹{amount} प्रति {unit}। संदर्भ {reference}।"
    )
