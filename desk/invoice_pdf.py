"""Enterprise-grade A4 invoice PDF renderer for Dharti Agri Rentals."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
import os
import re
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.platypus import (
    Flowable,
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ZERO = Decimal("0.00")

# Dharti forest-green enterprise palette
BRAND_DARK = colors.HexColor("#164b38")
BRAND_MUTED = colors.HexColor("#1e4635")
BRAND_SOFT = colors.HexColor("#eef4f0")
BRAND_TINT = colors.HexColor("#f6f9f7")
TEXT_PRIMARY = colors.HexColor("#18241e")
TEXT_SECONDARY = colors.HexColor("#4b5c53")
TEXT_MUTED = colors.HexColor("#6a7b72")
BORDER_LIGHT = colors.HexColor("#d9e2db")
BORDER_MID = colors.HexColor("#b8c9be")

STATUS_STYLES = {
    "Paid": (colors.HexColor("#166534"), colors.HexColor("#ecfdf3"), "PAID"),
    "Partially paid": (colors.HexColor("#92400e"), colors.HexColor("#fffbeb"), "PARTIALLY PAID"),
    "Unpaid": (colors.HexColor("#991b1b"), colors.HexColor("#fef2f2"), "UNPAID"),
    "Overdue": (colors.HexColor("#991b1b"), colors.HexColor("#fef2f2"), "OVERDUE"),
    "Cancelled": (colors.HexColor("#475569"), colors.HexColor("#f1f5f9"), "CANCELLED"),
    "Written off": (colors.HexColor("#475569"), colors.HexColor("#f1f5f9"), "WRITTEN OFF"),
}

_FONT_DIRS = (
    "/usr/share/fonts/truetype/noto",
    os.path.join(os.path.dirname(__file__), "fonts"),
)
_DEVANAGARI_RE = re.compile(r"([\u0900-\u097F]+)")
_FONTS_INITIALIZED = False
_BASE_FONT = "Helvetica"
_BOLD_FONT = "Helvetica-Bold"
_DEVA_FONT = None
_DEVA_BOLD_FONT = None


def _ensure_fonts():
    """Register Noto Sans and Noto Sans Devanagari TTF fonts if available."""
    global _FONTS_INITIALIZED, _BASE_FONT, _BOLD_FONT, _DEVA_FONT, _DEVA_BOLD_FONT
    if _FONTS_INITIALIZED:
        return
    _FONTS_INITIALIZED = True

    def find_font(filename):
        for folder in _FONT_DIRS:
            path = os.path.join(folder, filename)
            if os.path.isfile(path):
                return path
        return None

    reg_path = find_font("NotoSans-Regular.ttf")
    bold_path = find_font("NotoSans-Bold.ttf")
    if reg_path:
        pdfmetrics.registerFont(TTFont("NotoSans", reg_path))
        _BASE_FONT = "NotoSans"
        if bold_path:
            pdfmetrics.registerFont(TTFont("NotoSans-Bold", bold_path))
            _BOLD_FONT = "NotoSans-Bold"
        else:
            _BOLD_FONT = "NotoSans"

    deva_path = find_font("NotoSansDevanagari-Regular.ttf")
    deva_bold_path = find_font("NotoSansDevanagari-Bold.ttf")
    if deva_path:
        pdfmetrics.registerFont(TTFont("NotoSansDevanagari", deva_path))
        _DEVA_FONT = "NotoSansDevanagari"
        if deva_bold_path:
            pdfmetrics.registerFont(TTFont("NotoSansDevanagari-Bold", deva_bold_path))
            _DEVA_BOLD_FONT = "NotoSansDevanagari-Bold"
        else:
            _DEVA_BOLD_FONT = "NotoSansDevanagari"


def _rich_text(value, bold=False):
    """Escape text for ReportLab Paragraph and switch to Devanagari font for Hindi runs."""
    text = str(value or "")
    if _BASE_FONT == "Helvetica":
        # Without embedded Unicode fonts, replace unsupported characters safely.
        text = text.replace("\u20b9", "INR ")
    if not _DEVA_FONT:
        return escape(text)
    deva_name = _DEVA_BOLD_FONT if bold else _DEVA_FONT
    parts = _DEVANAGARI_RE.split(text)
    out = []
    for idx, part in enumerate(parts):
        if not part:
            continue
        escaped = escape(part)
        if idx % 2 == 1:
            out.append(f'<font name="{deva_name}">{escaped}</font>')
        else:
            out.append(escaped)
    return "".join(out)


def format_inr(value):
    """Format a numeric value in Indian currency grouping (e.g. ₹1,23,456.00)."""
    dec = Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if dec < 0 else ""
    dec = abs(dec)
    whole, frac = f"{dec:.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.append(head[-2:])
            head = head[:-2]
        if head:
            groups.append(head)
        grouped = ",".join(reversed(groups)) + "," + tail
    else:
        grouped = whole
    symbol = "\u20b9" if _BASE_FONT != "Helvetica" else "INR "
    return f"{sign}{symbol}{grouped}.{frac}"


def format_quantity(qty, unit=""):
    """Format quantities naturally (e.g. 1 acre, 2.5 hours) without trailing zeros."""
    dec = Decimal(str(qty or 0)).normalize()
    txt = format(dec, "f")
    if "." in txt:
        txt = txt.rstrip("0").rstrip(".")
    unit_clean = (unit or "").strip()
    return f"{txt} {unit_clean}".strip()


_ONES = (
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen",
)
_TENS = ("", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")


def _two_digits(n):
    if n < 20:
        return _ONES[n]
    return f"{_TENS[n // 10]} {_ONES[n % 10]}".strip()


def _indian_words(n):
    if n == 0:
        return "Zero"
    parts = []
    crore, n = divmod(n, 10000000)
    lakh, n = divmod(n, 100000)
    thousand, n = divmod(n, 1000)
    hundred, rem = divmod(n, 100)
    if crore:
        parts.append(f"{_indian_words(crore)} Crore")
    if lakh:
        parts.append(f"{_two_digits(lakh)} Lakh")
    if thousand:
        parts.append(f"{_two_digits(thousand)} Thousand")
    if hundred:
        parts.append(f"{_ONES[hundred]} Hundred")
    if rem:
        parts.append(_two_digits(rem))
    return " ".join(parts)


def amount_in_words(value):
    """Convert an INR amount into Indian numbering words."""
    dec = abs(Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    rupees = int(dec)
    paise = int((dec - rupees) * 100)
    words = f"Rupees {_indian_words(rupees)}"
    if paise:
        words += f" and {_two_digits(paise)} Paise"
    return f"{words} Only"


class _DhartiMark(Flowable):
    """Crisp vector Dharti emblem for the invoice header."""

    def __init__(self, size=10 * mm):
        super().__init__()
        self.size = size
        self.width = size
        self.height = size

    def draw(self):
        c = self.canv
        s = self.size
        c.saveState()
        c.setFillColor(BRAND_DARK)
        c.roundRect(0, 0, s, s, 2.2 * mm, stroke=0, fill=1)
        # Stylized leaf / furrow strokes inside the badge
        c.setStrokeColor(colors.white)
        c.setLineWidth(1.2)
        c.setLineCap(1)
        c.line(s * 0.25, s * 0.28, s * 0.75, s * 0.28)
        c.line(s * 0.30, s * 0.45, s * 0.70, s * 0.45)
        c.setFillColor(colors.HexColor("#a7f3d0"))
        p = c.beginPath()
        p.moveTo(s * 0.50, s * 0.82)
        p.curveTo(s * 0.72, s * 0.74, s * 0.70, s * 0.55, s * 0.50, s * 0.52)
        p.curveTo(s * 0.30, s * 0.55, s * 0.28, s * 0.74, s * 0.50, s * 0.82)
        c.drawPath(p, stroke=0, fill=1)
        c.restoreState()


class _NumberedCanvas(pdf_canvas.Canvas):
    """Canvas that renders a clean enterprise footer with 'Page X of Y'."""

    def __init__(self, *args, footer_left="", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []
        self._footer_left = footer_left

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total_pages)
            super().showPage()
        super().save()

    def _draw_footer(self, total_pages):
        self.saveState()
        self.setStrokeColor(BORDER_LIGHT)
        self.setLineWidth(0.6)
        self.line(16 * mm, 13.5 * mm, A4[0] - 16 * mm, 13.5 * mm)
        self.setFont(_BASE_FONT, 7.5)
        self.setFillColor(TEXT_MUTED)
        self.drawString(16 * mm, 9 * mm, self._footer_left)
        self.drawRightString(A4[0] - 16 * mm, 9 * mm, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def _styles():
    return {
        "brand": ParagraphStyle("Brand", fontName=_BOLD_FONT, fontSize=15, leading=18, textColor=BRAND_DARK),
        "brand_sub": ParagraphStyle("BrandSub", fontName=_BASE_FONT, fontSize=8.2, leading=11.5, textColor=TEXT_SECONDARY),
        "doc_type": ParagraphStyle("DocType", fontName=_BOLD_FONT, fontSize=18, leading=21, textColor=BRAND_DARK, alignment=TA_RIGHT),
        "meta_label": ParagraphStyle("MetaLabel", fontName=_BASE_FONT, fontSize=8.2, leading=11.5, textColor=TEXT_MUTED, alignment=TA_RIGHT),
        "meta_val": ParagraphStyle("MetaVal", fontName=_BOLD_FONT, fontSize=8.5, leading=11.5, textColor=TEXT_PRIMARY, alignment=TA_RIGHT),
        "section_label": ParagraphStyle("SectionLabel", fontName=_BOLD_FONT, fontSize=7.8, leading=10, textColor=BRAND_DARK, spaceAfter=3),
        "body": ParagraphStyle("Body", fontName=_BASE_FONT, fontSize=8.6, leading=12, textColor=TEXT_PRIMARY),
        "body_bold": ParagraphStyle("BodyBold", fontName=_BOLD_FONT, fontSize=9.2, leading=12.5, textColor=TEXT_PRIMARY),
        "body_muted": ParagraphStyle("BodyMuted", fontName=_BASE_FONT, fontSize=8, leading=11, textColor=TEXT_SECONDARY),
        "th": ParagraphStyle("TH", fontName=_BOLD_FONT, fontSize=8, leading=10.5, textColor=colors.white),
        "th_right": ParagraphStyle("THRight", fontName=_BOLD_FONT, fontSize=8, leading=10.5, textColor=colors.white, alignment=TA_RIGHT),
        "th_center": ParagraphStyle("THCenter", fontName=_BOLD_FONT, fontSize=8, leading=10.5, textColor=colors.white, alignment=TA_CENTER),
        "td": ParagraphStyle("TD", fontName=_BASE_FONT, fontSize=8.4, leading=11.5, textColor=TEXT_PRIMARY),
        "td_right": ParagraphStyle("TDRight", fontName=_BASE_FONT, fontSize=8.4, leading=11.5, textColor=TEXT_PRIMARY, alignment=TA_RIGHT),
        "td_center": ParagraphStyle("TDCenter", fontName=_BASE_FONT, fontSize=8.4, leading=11.5, textColor=TEXT_PRIMARY, alignment=TA_CENTER),
        "td_bold_right": ParagraphStyle("TDBoldRight", fontName=_BOLD_FONT, fontSize=8.6, leading=11.5, textColor=TEXT_PRIMARY, alignment=TA_RIGHT),
        "sum_label": ParagraphStyle("SumLabel", fontName=_BASE_FONT, fontSize=8.5, leading=11.5, textColor=TEXT_SECONDARY),
        "sum_val": ParagraphStyle("SumVal", fontName=_BASE_FONT, fontSize=8.5, leading=11.5, textColor=TEXT_PRIMARY, alignment=TA_RIGHT),
        "sum_total_lbl": ParagraphStyle("SumTotalLbl", fontName=_BOLD_FONT, fontSize=9.4, leading=12.5, textColor=BRAND_DARK),
        "sum_total_val": ParagraphStyle("SumTotalVal", fontName=_BOLD_FONT, fontSize=9.4, leading=12.5, textColor=BRAND_DARK, alignment=TA_RIGHT),
        "sum_due_lbl": ParagraphStyle("SumDueLbl", fontName=_BOLD_FONT, fontSize=10, leading=13, textColor=TEXT_PRIMARY),
        "sum_due_val": ParagraphStyle("SumDueVal", fontName=_BOLD_FONT, fontSize=10, leading=13, textColor=TEXT_PRIMARY, alignment=TA_RIGHT),
        "note": ParagraphStyle("Note", fontName=_BASE_FONT, fontSize=7.8, leading=10.8, textColor=TEXT_SECONDARY),
        "note_bold": ParagraphStyle("NoteBold", fontName=_BOLD_FONT, fontSize=8, leading=11, textColor=TEXT_PRIMARY),
    }


def _status_badge(status, is_overdue=False, days_overdue=0):
    """Build a compact status badge with both text label and colour."""
    key = "Overdue" if (is_overdue and status in ("Unpaid", "Partially paid")) else status
    fg, bg, label = STATUS_STYLES.get(key, (TEXT_PRIMARY, BRAND_SOFT, status.upper()))
    if is_overdue and status == "Partially paid":
        label = f"PARTIALLY PAID · OVERDUE ({days_overdue}d)"
    elif is_overdue:
        label = f"OVERDUE ({days_overdue}d)"
    badge_style = ParagraphStyle(
        "StatusBadge",
        fontName=_BOLD_FONT,
        fontSize=7.6,
        leading=9.5,
        textColor=fg,
        alignment=TA_CENTER,
    )
    tbl = Table([[Paragraph(_rich_text(label, bold=True), badge_style)]], hAlign="RIGHT")
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 0.6, fg),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    return tbl


def build_invoice_pdf(invoice, office, *, test_mode=None):
    """Render an enterprise A4 invoice PDF and return raw PDF bytes."""
    _ensure_fonts()
    st = _styles()
    stream = BytesIO()

    if test_mode is None:
        key = os.getenv("RAZORPAY_KEY_ID", "")
        has_rzp_receipt = any(getattr(r, "method", "") == "razorpay" for r in invoice.get("receipts", []))
        test_mode = key.startswith("rzp_test_") and (Decimal(str(invoice.get("due", 0))) > 0 or has_rzp_receipt)

    footer_bits = [office.get("name") or "Dharti Agri Rentals"]
    if office.get("phone"):
        footer_bits.append(f"Phone: {office['phone']}")
    footer_bits.append("Computer-generated invoice")
    footer_left = " · ".join(footer_bits)

    doc = SimpleDocTemplate(
        stream,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=15 * mm,
        bottomMargin=19 * mm,
        title=f"Invoice {invoice['invoice_number']}",
        author=office.get("name") or "Dharti Agri Rentals",
    )

    story = []
    # 1. Header: Logo + Company Details (left) | INVOICE + Metadata (right)
    company_lines = [Paragraph(_rich_text(office.get("name") or "Dharti Agri Rentals", bold=True), st["brand"])]
    contact_parts = []
    if office.get("address"):
        contact_parts.append(office["address"])
    if office.get("phone"):
        contact_parts.append(f"Phone: {office['phone']}")
    if office.get("email"):
        contact_parts.append(f"Email: {office['email']}")
    if contact_parts:
        company_lines.append(Paragraph(_rich_text("\n".join(contact_parts)).replace("\n", "<br/>"), st["brand_sub"]))

    brand_block = Table([[_DhartiMark(10 * mm), company_lines]], colWidths=[12.5 * mm, 82 * mm])
    brand_block.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))

    meta_rows = [
        [Paragraph("INVOICE", st["doc_type"]), ""],
        [Paragraph("Invoice No.", st["meta_label"]), Paragraph(_rich_text(invoice["invoice_number"], bold=True), st["meta_val"])],
        [Paragraph("Issue Date", st["meta_label"]), Paragraph(_rich_text(f"{invoice['invoice_date']:%d %b %Y}", bold=True), st["meta_val"])],
    ]
    if invoice.get("due_date"):
        meta_rows.append([
            Paragraph("Due Date", st["meta_label"]),
            Paragraph(_rich_text(f"{invoice['due_date']:%d %b %Y}", bold=True), st["meta_val"]),
        ])
    badge = _status_badge(
        invoice["status"],
        is_overdue=bool(invoice.get("is_overdue")),
        days_overdue=int(invoice.get("days_overdue") or 0),
    )
    meta_rows.append([Paragraph("Status", st["meta_label"]), badge])

    meta_table = Table(meta_rows, colWidths=[30 * mm, 53.5 * mm], hAlign="RIGHT")
    meta_table.setStyle(TableStyle([
        ("SPAN", (0, 0), (1, 0)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))

    header = Table([[brand_block, meta_table]], colWidths=[94.5 * mm, 83.5 * mm])
    header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(header)
    story.append(Spacer(1, 4 * mm))
    story.append(HRFlowable(width="100%", thickness=0.8, color=BORDER_MID, spaceAfter=4 * mm))

    # 2. Customer (Bill To) and Service Details (two-column layout)
    farmer = invoice.get("farmer")
    req = invoice.get("request")
    charge = invoice.get("charge")
    job = getattr(charge, "job", None) if charge else None

    bill_to_lines = [Paragraph("BILL TO", st["section_label"])]
    farmer_name = farmer.name if farmer else invoice.get("farmer_name", "Farmer")
    bill_to_lines.append(Paragraph(_rich_text(farmer_name, bold=True), st["body_bold"]))
    if farmer and farmer.pk:
        bill_to_lines.append(Paragraph(_rich_text(f"Farmer ID: FRM-{farmer.pk:06d}"), st["body_muted"]))
    if farmer and getattr(farmer, "phone", ""):
        bill_to_lines.append(Paragraph(_rich_text(f"Phone: {farmer.phone}"), st["body"]))
    village_parts = []
    if farmer and getattr(farmer, "village", None):
        village_parts.append(farmer.village.name)
        if getattr(farmer.village, "district", ""):
            village_parts.append(farmer.village.district)
    if village_parts:
        bill_to_lines.append(Paragraph(_rich_text(f"Village: {', '.join(village_parts)}"), st["body"]))
    if farmer and getattr(farmer, "address", ""):
        bill_to_lines.append(Paragraph(_rich_text(farmer.address), st["body_muted"]))

    svc_lines = [Paragraph("SERVICE DETAILS", st["section_label"])]
    if req and getattr(req, "order_id", None) and getattr(req, "order", None):
        svc_lines.append(Paragraph(_rich_text(f"Order Ref: {req.order.order_ref}"), st["body"]))
    if invoice.get("booking_number") and invoice["booking_number"] != "—":
        svc_lines.append(Paragraph(_rich_text(f"Booking Ref: {invoice['booking_number']}"), st["body"]))
    if invoice.get("job_number"):
        svc_lines.append(Paragraph(_rich_text(f"Job Ref: {invoice['job_number']}"), st["body"]))
    if req and getattr(req, "plot", None):
        plot = req.plot
        plot_txt = f"{plot.label} ({format_quantity(plot.acres, 'acres')})" if getattr(plot, "acres", None) else plot.label
        svc_lines.append(Paragraph(_rich_text(f"Field: {plot_txt}"), st["body"]))
    completed_at = getattr(job, "end", None) or getattr(job, "ended_at", None)
    if completed_at:
        svc_lines.append(Paragraph(_rich_text(f"Completed: {timezone.localdate(completed_at):%d %b %Y}"), st["body"]))
    elif req and getattr(req, "desired", None):
        svc_lines.append(Paragraph(_rich_text(f"Service Date: {timezone.localdate(req.desired):%d %b %Y}"), st["body"]))
    if job and getattr(job, "machine", None) and getattr(job.machine, "resource", None):
        res = job.machine.resource
        eq_label = f"{res.equipment_type.name} · {res.code}" if getattr(res, "equipment_type_id", None) else res.code
        svc_lines.append(Paragraph(_rich_text(f"Equipment: {eq_label}"), st["body_muted"]))

    info_grid = Table([[bill_to_lines, svc_lines]], colWidths=[92 * mm, 86 * mm])
    info_grid.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_TINT),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ("LINEBEFORE", (1, 0), (1, 0), 0.5, BORDER_LIGHT),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(info_grid)
    story.append(Spacer(1, 5 * mm))

    # 3. Invoice Line Items Table
    items = invoice.get("items")
    if not items:
        items = [{
            "description": invoice["description"],
            "subtext": "",
            "quantity": invoice["quantity"],
            "unit": invoice["unit"],
            "rate": invoice["rate"],
            "discount": invoice.get("discount", ZERO),
            "amount": invoice["subtotal"],
        }]

    has_discount = any(Decimal(str(it.get("discount", 0))) > 0 for it in items)
    if has_discount:
        col_widths = [10 * mm, 66 * mm, 16 * mm, 18 * mm, 22 * mm, 22 * mm, 24 * mm]
        headers = [
            Paragraph("Sl.", st["th_center"]),
            Paragraph("Service Description", st["th"]),
            Paragraph("Qty", st["th_right"]),
            Paragraph("Unit", st["th"]),
            Paragraph("Unit Rate", st["th_right"]),
            Paragraph("Discount", st["th_right"]),
            Paragraph("Amount", st["th_right"]),
        ]
    else:
        col_widths = [11 * mm, 82 * mm, 17 * mm, 20 * mm, 24 * mm, 24 * mm]
        headers = [
            Paragraph("Sl.", st["th_center"]),
            Paragraph("Service Description", st["th"]),
            Paragraph("Qty", st["th_right"]),
            Paragraph("Unit", st["th"]),
            Paragraph("Unit Rate", st["th_right"]),
            Paragraph("Amount", st["th_right"]),
        ]

    line_rows = [headers]
    for idx, item in enumerate(items, start=1):
        desc_html = _rich_text(item["description"], bold=True)
        if item.get("subtext"):
            desc_html += f'<br/><font size="7.5" color="#6a7b72">{_rich_text(item["subtext"])}</font>'
        qty_txt = format_quantity(item["quantity"])
        unit_txt = str(item.get("unit") or "").strip() or "unit"
        row = [
            Paragraph(str(idx), st["td_center"]),
            Paragraph(desc_html, st["td"]),
            Paragraph(_rich_text(qty_txt), st["td_right"]),
            Paragraph(_rich_text(unit_txt), st["td"]),
            Paragraph(_rich_text(format_inr(item["rate"])), st["td_right"]),
        ]
        if has_discount:
            disc_val = Decimal(str(item.get("discount", 0)))
            disc_txt = f"-{format_inr(disc_val)}" if disc_val > 0 else "—"
            row.append(Paragraph(_rich_text(disc_txt), st["td_right"]))
        row.append(Paragraph(_rich_text(format_inr(item["amount"]), bold=True), st["td_bold_right"]))
        line_rows.append(row)

    items_table = Table(line_rows, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_MUTED),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 1), (-1, -2), 0.45, BORDER_LIGHT),
        ("LINEBELOW", (0, -1), (-1, -1), 0.8, BORDER_MID),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 4 * mm))

    # 4. Financial Summary + Amount in Words
    subtotal = Decimal(str(invoice.get("subtotal", 0)))
    discount = Decimal(str(invoice.get("discount", 0)))
    debit_adj = Decimal(str(invoice.get("debit_adjustments", 0)))
    tax = Decimal(str(invoice.get("tax", 0)))
    total = Decimal(str(invoice.get("total", 0)))
    paid = Decimal(str(invoice.get("paid", 0)))
    written_off = Decimal(str(invoice.get("written_off", 0)))
    due = Decimal(str(invoice.get("due", 0)))

    sum_rows = [
        [Paragraph("Subtotal", st["sum_label"]), Paragraph(_rich_text(format_inr(subtotal)), st["sum_val"])],
    ]
    if discount > 0:
        sum_rows.append([Paragraph("Discount / Credit Notes", st["sum_label"]), Paragraph(_rich_text(f"-{format_inr(discount)}"), st["sum_val"])])
    if debit_adj > 0:
        sum_rows.append([Paragraph("Additional Charges", st["sum_label"]), Paragraph(_rich_text(format_inr(debit_adj)), st["sum_val"])])
    if tax > 0:
        sum_rows.append([Paragraph("Tax", st["sum_label"]), Paragraph(_rich_text(format_inr(tax)), st["sum_val"])])

    total_row_idx = len(sum_rows)
    sum_rows.append([Paragraph("Invoice Total", st["sum_total_lbl"]), Paragraph(_rich_text(format_inr(total), bold=True), st["sum_total_val"])])
    sum_rows.append([Paragraph("Amount Paid", st["sum_label"]), Paragraph(_rich_text(format_inr(paid)), st["sum_val"])])
    if written_off > 0:
        sum_rows.append([Paragraph("Authorized Write-Off", st["sum_label"]), Paragraph(_rich_text(f"-{format_inr(written_off)}"), st["sum_val"])])

    due_row_idx = len(sum_rows)
    sum_rows.append([Paragraph("Balance Due", st["sum_due_lbl"]), Paragraph(_rich_text(format_inr(due), bold=True), st["sum_due_val"])])

    sum_table = Table(sum_rows, colWidths=[46 * mm, 32 * mm])
    due_bg = colors.HexColor("#fef2f2") if (due > 0 and invoice.get("is_overdue")) else BRAND_SOFT
    sum_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("BACKGROUND", (0, total_row_idx), (-1, total_row_idx), BRAND_TINT),
        ("LINEABOVE", (0, total_row_idx), (-1, total_row_idx), 0.6, BORDER_MID),
        ("BACKGROUND", (0, due_row_idx), (-1, due_row_idx), due_bg),
        ("LINEABOVE", (0, due_row_idx), (-1, due_row_idx), 0.8, BRAND_DARK),
        ("LINEBELOW", (0, due_row_idx), (-1, due_row_idx), 0.8, BRAND_DARK),
    ]))

    words_box = [
        Paragraph("INVOICE TOTAL IN WORDS", st["section_label"]),
        Paragraph(_rich_text(amount_in_words(total)), st["body"]),
    ]
    if invoice.get("due_note"):
        words_box.append(Spacer(1, 2 * mm))
        words_box.append(Paragraph(_rich_text(f"Payment Terms Note: {invoice['due_note']}"), st["note"]))

    summary_split = Table([[words_box, sum_table]], colWidths=[96 * mm, 82 * mm])
    summary_split.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (0, 0), 0),
        ("RIGHTPADDING", (0, 0), (0, 0), 10),
        ("LEFTPADDING", (1, 0), (1, 0), 4),
        ("RIGHTPADDING", (1, 0), (1, 0), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(KeepTogether(summary_split))
    story.append(Spacer(1, 5 * mm))

    # 5. Payment History
    receipts = list(invoice.get("receipts") or [])
    reversed_ids = set(invoice.get("reversed_receipt_ids") or set())
    if receipts:
        pmt_elements = [Paragraph("PAYMENT HISTORY", st["section_label"])]
        pmt_rows = [[
            Paragraph("Receipt No.", st["th"]),
            Paragraph("Date", st["th"]),
            Paragraph("Method", st["th"]),
            Paragraph("Transaction Ref", st["th"]),
            Paragraph("Status", st["th"]),
            Paragraph("Amount", st["th_right"]),
        ]]
        for r in receipts:
            is_rev = r.pk in reversed_ids
            status_txt = "Reversed" if is_rev else "Received"
            amt_txt = f"-{format_inr(r.amount)}" if is_rev else format_inr(r.amount)
            pmt_rows.append([
                Paragraph(_rich_text(f"REC-{r.pk:06d}"), st["td"]),
                Paragraph(_rich_text(timezone.localdate(r.created_at).strftime("%d %b %Y")), st["td"]),
                Paragraph(_rich_text(r.method.replace("_", " ").title()), st["td"]),
                Paragraph(_rich_text(r.reference or "—"), st["td"]),
                Paragraph(_rich_text(status_txt), st["td"]),
                Paragraph(_rich_text(amt_txt), st["td_right"]),
            ])
        pmt_rows.append([
            Paragraph("Total Valid Payments Received", st["note_bold"]),
            "", "", "", "",
            Paragraph(_rich_text(format_inr(paid), bold=True), st["td_bold_right"]),
        ])
        pmt_table = Table(
            pmt_rows,
            colWidths=[28 * mm, 26 * mm, 26 * mm, 48 * mm, 22 * mm, 28 * mm],
            repeatRows=1,
            hAlign="LEFT",
        )
        pmt_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_MUTED),
            ("SPAN", (0, -1), (4, -1)),
            ("BACKGROUND", (0, -1), (-1, -1), BRAND_TINT),
            ("LINEBELOW", (0, 1), (-1, -2), 0.45, BORDER_LIGHT),
            ("LINEABOVE", (0, -1), (-1, -1), 0.6, BORDER_MID),
            ("LINEBELOW", (0, -1), (-1, -1), 0.6, BORDER_MID),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ]))
        pmt_elements.append(pmt_table)
        story.append(KeepTogether(pmt_elements))
    else:
        story.append(Paragraph("PAYMENT HISTORY", st["section_label"]))
        story.append(Paragraph("No payments received yet. Status: Unpaid.", st["body_muted"]))

    story.append(Spacer(1, 5 * mm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_LIGHT, spaceAfter=3 * mm))

    # 6. Footer Notes & Payment Instructions
    notes = []
    if due > 0:
        notes.append("Payment Instructions: Settle via Cash, UPI, or online through your Dharti Farmer Portal.")
    if test_mode:
        notes.append("Note: Online payments are currently configured in Razorpay test mode.")
    notes.append("Thank you for choosing Dharti Agri Rentals. This is a computer-generated invoice.")
    for line in notes:
        story.append(Paragraph(_rich_text(line), st["note"]))

    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: _NumberedCanvas(*args, footer_left=footer_left, **kwargs),
    )
    return stream.getvalue()
