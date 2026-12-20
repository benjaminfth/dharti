"""Read-only farmer billing projections over ledger invoices and receipts."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone

from ledger.models import Charge, Credit, Receipt
from .catalog import business
from .models import EquipmentType

ZERO = Decimal("0.00")


def charges_for(farmer):
    return Charge.objects.filter(
        Q(request__farmer=farmer) | Q(job__request__farmer=farmer)
    ).select_related(
        "request__farmer__village", "request__plot", "job__request__farmer__village",
        "job__request__plot", "job__machine__resource", "village",
    ).order_by("-created_at", "-pk")


def request_for(charge):
    if charge.job_id:
        return charge.job.request
    return charge.request


def payments_for(charge):
    return list(Receipt.objects.filter(charge=charge).select_related("actor").order_by("created_at", "pk"))


def invoice_data(charge, today=None, *, type_names=None):
    today = today or timezone.localdate()
    request = request_for(charge)
    receipts = payments_for(charge)
    paid = sum((item.amount for item in receipts), ZERO)
    due = charge.amount - paid
    credit = Credit.objects.filter(request=request).first() if request else None
    due_date = credit.due if credit else None
    status = "Paid" if due <= 0 else "Overdue" if due_date and due_date < today else (
        "Partially paid" if paid > 0 else "Unpaid")
    service = request.service if request and request.service else "Farm service"
    if charge.kind == "tool_base":
        description = "Tool rental"
    elif charge.kind == "tool_late":
        description = "Tool late charge"
    else:
        name = (type_names.get(service) if type_names is not None
                else EquipmentType.objects.filter(code=service).values_list("name", flat=True).first())
        description = name or service.replace("_", " ").title()
    quantity, unit = charge.quantity, charge.unit
    farmer = request.farmer if request else None
    return {
        "charge": charge, "request": request, "farmer": farmer, "receipts": receipts,
        "invoice_number": f"BILL-{charge.pk:06d}", "invoice_date": timezone.localdate(charge.created_at),
        "due_date": due_date, "description": description,
        "quantity": quantity, "unit": unit, "rate": charge.rate, "subtotal": charge.amount,
        "discount": ZERO, "tax": ZERO, "total": charge.amount, "paid": paid, "due": due,
        "status": status, "job_number": f"JOB-{charge.job_id:06d}" if charge.job_id else None,
        "booking_number": f"#{request.pk}" if request else "—",
    }


def invoice_rows(charges):
    type_names = dict(EquipmentType.objects.values_list("code", "name"))
    return [invoice_data(charge, type_names=type_names) for charge in charges]


def summary(rows):
    billed = sum((row["total"] for row in rows), ZERO)
    paid = sum((row["paid"] for row in rows), ZERO)
    overdue = sum((row["due"] for row in rows if row["status"] == "Overdue"), ZERO)
    return {"billed": billed, "paid": paid, "outstanding": billed - paid, "overdue": overdue}


def business_info():
    row = business()
    return {"name": row.name or "Dharti Agri Rentals", "phone": row.phone}


def period_bounds(start, end):
    zone = timezone.get_current_timezone()
    beginning = timezone.make_aware(datetime.combine(start, time.min), zone)
    ending = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min), zone)
    return beginning, ending


def statement_data(farmer, start, end):
    all_charges = charges_for(farmer)
    all_receipts = Receipt.objects.filter(charge__in=all_charges).select_related("charge")
    beginning, ending = period_bounds(start, end)
    opening_charges = all_charges.filter(created_at__lt=beginning).aggregate(total=Sum("amount"))["total"] or ZERO
    opening_receipts = all_receipts.filter(created_at__lt=beginning).aggregate(total=Sum("amount"))["total"] or ZERO
    opening = opening_charges - opening_receipts

    charges = list(all_charges.filter(created_at__gte=beginning, created_at__lt=ending))
    receipts = list(all_receipts.filter(created_at__gte=beginning, created_at__lt=ending))
    transactions = []
    for charge in charges:
        item = invoice_data(charge)
        transactions.append({
            "at": charge.created_at, "kind": "Invoice", "reference": item["invoice_number"],
            "description": item["description"], "charge": charge.amount, "payment": ZERO,
            "invoice_id": charge.pk, "receipt_id": None,
        })
    for receipt in receipts:
        item = invoice_data(receipt.charge)
        transactions.append({
            "at": receipt.created_at, "kind": "Payment", "reference": f"REC-{receipt.pk:06d}",
            "description": f"{item['invoice_number']} · {receipt.method.replace('_', ' ').title()}",
            "charge": ZERO, "payment": receipt.amount, "invoice_id": receipt.charge_id,
            "receipt_id": receipt.pk,
        })
    transactions.sort(key=lambda item: (item["at"], 0 if item["kind"] == "Invoice" else 1, item["reference"]))
    balance = opening
    for item in transactions:
        balance += item["charge"] - item["payment"]
        item["balance"] = balance
    total_charges = sum((item["charge"] for item in transactions), ZERO)
    total_payments = sum((item["payment"] for item in transactions), ZERO)
    return {
        "farmer": farmer, "start": start, "end": end, "opening": opening,
        "transactions": transactions, "charges": total_charges, "payments": total_payments,
        "closing": opening + total_charges - total_payments,
    }


def parse_period(request):
    today = timezone.localdate()
    default_start = today.replace(day=1)
    start_value, end_value = request.GET.get("from", default_start.isoformat()), request.GET.get("to", today.isoformat())
    try:
        start, end = date.fromisoformat(start_value), date.fromisoformat(end_value)
    except (TypeError, ValueError):
        return None
    if start.isoformat() != start_value or end.isoformat() != end_value or start > end:
        return None
    if end > today or (end - start).days > 3660:
        return None
    return start, end


def pdf_response(filename, title, sections, footer=None):
    """Build a compact, multi-page A4 financial document without mutating ledger data."""
    from io import BytesIO
    from xml.sax.saxutils import escape
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether

    def ascii_text(value):
        return str(value).encode("cp1252", "replace").decode("cp1252")

    def p(value, style="BodyText"):
        return Paragraph(escape(ascii_text(value)), styles[style])

    stream = BytesIO()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Brand", parent=styles["Heading1"], textColor=colors.HexColor("#164b38"),
                              fontSize=18, leading=22, spaceAfter=5))
    styles.add(ParagraphStyle(name="DocTitle", parent=styles["Heading2"], textColor=colors.HexColor("#20372c"),
                              fontSize=14, leading=18, spaceBefore=8, spaceAfter=8))
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=8.5, leading=11))
    styles.add(ParagraphStyle(name="Right", parent=styles["BodyText"], alignment=TA_RIGHT))
    document = SimpleDocTemplate(stream, pagesize=A4, rightMargin=16*mm, leftMargin=16*mm,
                                 topMargin=17*mm, bottomMargin=18*mm, title=title,
                                 author="Dharti Agri Rentals")
    story = []
    for section in sections:
        kind = section[0]
        if kind == "brand":
            story.extend([p(section[1], "Brand"), p(section[2], "Small"), Spacer(1, 6)])
        elif kind == "title":
            story.append(p(section[1], "DocTitle"))
        elif kind == "paragraph":
            story.append(p(section[1], section[2] if len(section) > 2 else "BodyText"))
        elif kind == "table":
            headers, rows, widths = section[1], section[2], section[3]
            data = [[p(item, "Small") for item in headers]]
            data.extend([[p(value, "Small") for value in row] for row in rows])
            table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf1ec")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#18382c")),
                ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#d9e2db")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]))
            story.extend([table, Spacer(1, 8)])
        elif kind == "summary":
            rows = [[p(label, "Small"), p(value, "Right")] for label, value in section[1]]
            table = Table(rows, colWidths=[100*mm, 55*mm], hAlign="RIGHT")
            table.setStyle(TableStyle([
                ("LINEABOVE", (0, 0), (-1, 0), .7, colors.HexColor("#99b3a2")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(KeepTogether(table))
    def draw_page(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#d9e2db"))
        canvas.line(16*mm, 13*mm, A4[0]-16*mm, 13*mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64746a"))
        canvas.drawString(16*mm, 8.5*mm, footer or "Dharti Agri Rentals · INR")
        canvas.drawRightString(A4[0]-16*mm, 8.5*mm, f"Page {doc.page}")
        canvas.restoreState()
    document.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    response_bytes = stream.getvalue()
    from django.http import HttpResponse
    response = HttpResponse(response_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
