"""Operations exposed to the authenticated farmer only."""
import json
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from uuid import uuid4
from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Prefetch, Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods
from reportlab.lib.units import mm

from .booking import cancel_farmer, farmer_cancellation_blocker
from . import booking_orders
from . import farmer_billing
from .farmer_billing import invoice_data, invoice_rows, pdf_response, parse_period, statement_data
from field.models import Job
from ledger.models import Charge, Credit, Receipt
from shared.commands import execute, check_version
from shared.errors import Problem
from . import intake
from .catalog import business
from .farmer_views import farmer_required, form_page, portal_farmer, token
from .models import BookingOrder, CompletionConfirmation, Farmer, FarmerIssue, Plot, Request, Slot, Village, Notice


LABELS = {"rotavator":"Tractor + Rotavator", "drill":"Seed Drill", "combine":"Combine Harvester",
          "reaper":"Straw Reaper", "tool":"Small Tools"}


def bookings_for(farmer):
    return Request.objects.filter(farmer=farmer).select_related("plot").order_by("-pk")


def cancellable_bookings(query):
    """Annotate the current facts that decide whether a farmer may cancel."""
    live_slots = Slot.objects.filter(request_id=OuterRef("pk"), released__isnull=True)
    jobs = Job.objects.filter(request_id=OuterRef("pk"))
    charges = Charge.objects.filter(Q(request_id=OuterRef("pk")) | Q(job__request_id=OuterRef("pk")))
    credits = Credit.objects.filter(request_id=OuterRef("pk"))
    return query.annotate(
        has_live_assignment=Exists(live_slots), has_job=Exists(jobs),
        has_financial_obligation=Exists(charges) | Exists(credits),
    )


def can_farmer_cancel(row):
    return (row.state in ("lead", "queued", "held")
            and not row.has_live_assignment and not row.has_job
            and not row.has_financial_obligation)


def charges_for(farmer):
    return farmer_billing.charges_for(farmer)


def financial(farmer):
    charges = charges_for(farmer)
    receipts = Receipt.objects.filter(charge__in=charges).select_related("charge")
    billed = charges.aggregate(total=Sum("amount", default=0))["total"]
    paid = receipts.aggregate(total=Sum("amount", default=0))["total"]
    return charges, receipts, billed, paid


def page(request, title, **context):
    farmer = farmer_required(request)
    return render(request, "farmer_portal.html", dict(title=title, farmer=farmer,
                  office=business(), **context))


@require_http_methods(["GET", "POST"])
def equipment(request):
    farmer = farmer_required(request)
    services = booking_orders.active_service_catalogue(farmer)
    plots_qs = list(Plot.objects.filter(farmer=farmer).select_related("village").order_by("label", "pk"))
    plots_data = [
        {
            "id": p.pk,
            "label": p.label,
            "village": p.village.name,
            "district": p.village.district,
            "acres": f"{p.acres:.2f}",
            "original": f"{p.original:g}",
            "unit": p.unit,
        }
        for p in plots_qs
    ]
    default_date = (timezone.localdate() + timedelta(days=1)).isoformat()
    initial_service = request.GET.get("service") if request.GET.get("service") in {s["key"] for s in services} else (
        services[0]["key"] if services else "rotavator"
    )

    if request.method == "POST":
        is_json = "application/json" in (request.content_type or "") or "application/json" in request.headers.get("Accept", "")
        raw_note = ""
        raw_lines = []
        sub_token = request.headers.get("Idempotency-Key") or request.POST.get("token")
        if "application/json" in (request.content_type or ""):
            try:
                body = json.loads(request.body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return JsonResponse({"code": "malformed", "message": "Invalid booking payload."}, status=400)
            raw_lines = body.get("lines", [])
            raw_note = body.get("note", "")
            sub_token = sub_token or body.get("token")
        elif "lines_json" in request.POST:
            try:
                raw_lines = json.loads(request.POST.get("lines_json") or "[]")
            except json.JSONDecodeError:
                raw_lines = []
            raw_note = request.POST.get("order_note", "")
        else:
            raw_lines = [{
                "service": request.POST.get("service"),
                "plot": request.POST.get("plot"),
                "crop": request.POST.get("crop"),
                "tool_type": request.POST.get("tool_type"),
                "quantity": request.POST.get("quantity"),
                "days": request.POST.get("days"),
                "duration": request.POST.get("duration"),
                "service_date": request.POST.get("service_date"),
                "preferred_time": request.POST.get("preferred_time"),
                "desired": request.POST.get("desired"),
                "latest": request.POST.get("latest"),
                "alternative_date": request.POST.get("alternative_date"),
                "note": request.POST.get("note"),
            }]
            raw_note = request.POST.get("order_note", "")

        try:
            ack = booking_orders.create_booking_order(
                actor_id=request.user.pk,
                farmer=farmer,
                token=sub_token,
                raw_lines=raw_lines,
                order_note=raw_note,
            )
            target_url = f"/farmer/orders/{ack['id']}/?submitted=1"
            if is_json:
                return JsonResponse({"id": ack["id"], "status": ack["status"], "redirect": target_url})
            return redirect(target_url)
        except Problem as exc:
            if is_json:
                return JsonResponse(exc.data, status=exc.status)
            return page(
                request,
                "New Booking",
                section="equipment",
                services=services,
                services_json=services,
                plots=plots_qs,
                plots_json=plots_data,
                default_date=default_date,
                initial_service=initial_service,
                error=exc.data["message"],
                order_note=raw_note,
                preserved_lines=raw_lines,
                submission_token=sub_token or str(uuid4()),
            )

    return page(
        request,
        "New Booking",
        section="equipment",
        services=services,
        services_json=services,
        plots=plots_qs,
        plots_json=plots_data,
        default_date=default_date,
        initial_service=initial_service,
        order_note="",
        preserved_lines=[],
        submission_token=str(uuid4()),
    )


@require_GET
def availability_check(request):
    farmer_required(request)
    service = request.GET.get("service", "")
    tool_type = request.GET.get("tool_type") or None
    raw_qty = request.GET.get("quantity", "1")
    try:
        quantity = max(1, int(Decimal(raw_qty)))
    except Exception:
        quantity = 1
    desired = latest = None
    if request.GET.get("date"):
        try:
            d = date.fromisoformat(request.GET["date"])
            t = time.fromisoformat(request.GET.get("time") or "08:00")
            desired = timezone.make_aware(datetime.combine(d, t), timezone.get_current_timezone())
            duration = int(request.GET.get("duration") or (1440 if service == "tool" else 180))
            latest = desired + timedelta(minutes=max(60, duration))
        except (ValueError, TypeError):
            desired = latest = None
    return JsonResponse(booking_orders.availability_guidance(
        service, desired=desired, latest=latest, tool_type=tool_type, quantity=quantity
    ))


@require_GET
def order_detail(request, id):
    farmer = farmer_required(request)
    order = get_object_or_404(BookingOrder.objects.filter(farmer=farmer), pk=id)
    lines = list(
        Request.objects.filter(order=order)
        .select_related("plot__village", "prerequisite", "deal")
        .order_by("pk")
    )
    summary = booking_orders.summarize_order(order, lines)
    slots_by_req = {}
    for s in Slot.objects.filter(request__in=lines, released=None).select_related("resource").order_by("start"):
        slots_by_req.setdefault(s.request_id, []).append(s)
    jobs_by_req = {}
    for j in Job.objects.filter(request__in=lines).select_related("machine__resource").order_by("-pk"):
        jobs_by_req.setdefault(j.request_id, []).append(j)
    charges_by_req = {}
    for c in Charge.objects.filter(Q(request__in=lines) | Q(job__request__in=lines)).select_related("job"):
        req_id = c.job.request_id if c.job_id else c.request_id
        charges_by_req.setdefault(req_id, []).append(c)

    enriched = []
    for line in lines:
        enriched.append({
            "line": line,
            "service_name": booking_orders.SERVICE_CATALOG_META.get(line.service, {}).get(
                "name", (line.service or "Service").title()
            ),
            "unit": booking_orders.SERVICE_CATALOG_META.get(line.service, {}).get("unit", "unit"),
            "slots": slots_by_req.get(line.pk, []),
            "jobs": jobs_by_req.get(line.pk, []),
            "charges": charges_by_req.get(line.pk, []),
        })

    return page(
        request,
        f"Booking Order {summary['order_ref']}",
        section="order_detail",
        order=order,
        summary=summary,
        lines=enriched,
        just_submitted=request.GET.get("submitted") == "1",
    )


class PlotForm(forms.Form):
    label = forms.CharField(max_length=255)
    village = forms.ModelChoiceField(Village.objects.order_by("district","name"))
    original = forms.DecimalField(min_value=Decimal("0.000001"), max_digits=16, decimal_places=6)
    unit = forms.ChoiceField(choices=[("acre","Acres"),("bigha","Bigha")])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["village"].label_from_instance = lambda v:f"{v.name}, {v.district}"


@require_GET
def plots(request, id=None):
    farmer = farmer_required(request)
    query = Plot.objects.filter(farmer=farmer).select_related("village")
    if id:
        return page(request, "Field details", section="plots", plot=get_object_or_404(query, pk=id), detail=True)
    return page(request, "My fields", section="plots", plots=query)


@require_http_methods(["GET","POST"])
def add_plot(request):
    farmer = farmer_required(request)
    form = PlotForm(request.POST or None, initial={"village":farmer.village_id})
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        data = {**data, "village":data["village"].pk, "original":format(data["original"],"f")}
        try:
            execute(actor_id=request.user.pk, roles={"Farmer"}, token=token(request),
                    action="farmer_plot", subject=f"farmer:{farmer.pk}", payload=data,
                    scope=portal_farmer, apply=lambda actor,target:intake.plot(None,{**data,"farmer":target.pk}))
            return redirect("/farmer/plots/")
        except Problem as exc:
            return form_page(request,"Add field",form,exc.data["message"])
    return form_page(request,"Add field",form)


@require_http_methods(["GET","POST"])
def edit_plot(request,id):
    farmer = farmer_required(request)
    plot = get_object_or_404(Plot,pk=id,farmer=farmer)
    form = PlotForm(request.POST or None,initial={"label":plot.label,"village":plot.village_id,
                                                "original":plot.original,"unit":plot.unit})
    if request.method == "GET":
        return form_page(request,"Edit field",form,back=f"/farmer/plots/{id}/")
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        payload = {**data,"village":data["village"].pk,"original":format(data["original"],"f")}
        def apply(actor,target):
            if Request.objects.filter(plot=target).exists():
                raise Problem(409,"historical_field","This field has booking history. Add a new field for changed measurements.")
            if Plot.objects.filter(farmer=target.farmer,village_id=payload["village"],
                                   label__iexact=payload["label"]).exclude(pk=target.pk).exists():
                raise Problem(409,"duplicate_reference","A field with that name already exists.")
            factor = Decimal(1) if payload["unit"]=="acre" else data["village"].factor
            if not factor:
                raise Problem(422,"missing_factor","Confirm the village conversion factor first.")
            from decimal import ROUND_HALF_UP
            acres=(data["original"]*factor).quantize(Decimal("0.000001"),rounding=ROUND_HALF_UP)
            if not 0 < acres < 10**10:
                raise Problem(422,"invalid_measurement","Check field area.")
            target.label,target.village_id,target.original,target.unit = (
                payload["label"],payload["village"],data["original"],payload["unit"])
            target.factor,target.acres=factor,acres
            target.save(update_fields=["label","village","original","unit","factor","acres"])
            return target.pk,"updated"
        try:
            execute(actor_id=request.user.pk,roles={"Farmer"},token=token(request),
                    action="farmer_plot_edit",subject=f"plot:{id}",payload=payload,
                    scope=lambda actor:Plot.objects.filter(pk=id,farmer__user=actor,
                        farmer__temporary_password=False).first(),apply=apply)
            return redirect("/farmer/plots/")
        except Problem as exc:
            return form_page(request,"Edit field",form,exc.data["message"],back=f"/farmer/plots/{id}/")
    return form_page(request,"Edit field",form)


class BookingForm(forms.Form):
    service = forms.ChoiceField(choices=list(LABELS.items()))
    plot = forms.ModelChoiceField(Plot.objects.none(), required=False)
    crop = forms.CharField(max_length=255, required=False)
    tool_type = forms.ChoiceField(choices=[("","—"),("SPR","Sprayer"),("PMP","Water pump")], required=False)
    requested_quantity = forms.DecimalField(
        min_value=Decimal("0.01"), max_digits=16, decimal_places=6, required=False,
        label="Requested quantity",
        widget=forms.NumberInput(attrs={"step": "0.01", "placeholder": "—"}),
    )
    desired = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"],
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
    )
    latest = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"],
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
    )
    duration = forms.IntegerField(min_value=1,max_value=43200,label="Estimated duration in minutes (1440 = one day)")
    alternative_date = forms.DateField(
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        label="Alternate date",
    )
    note = forms.CharField(max_length=255, required=False, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, farmer, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["plot"].queryset = Plot.objects.filter(farmer=farmer)
        self.fields["plot"].label_from_instance = lambda p:f"{p.label} · {p.acres} ac"

    def clean(self):
        data = super().clean()
        qty = data.get("requested_quantity")
        if data.get("service") == "tool":
            if not data.get("tool_type"):
                self.add_error("tool_type","Choose a tool.")
            if qty is not None and qty != qty.to_integral_value():
                self.add_error("requested_quantity", "Use a whole number of tools.")
            if data.get("duration") and data["duration"] % 1440:
                self.add_error("duration", "Use whole rental days (1440 minutes per day).")
            data["plot"],data["crop"] = None,None
        else:
            if not data.get("plot") or not data.get("crop"):
                self.add_error("plot","Choose your field and crop.")
            if qty is not None and data.get("plot") and data.get("service") in ("drill", "combine", "reaper"):
                if qty > data["plot"].acres:
                    self.add_error("requested_quantity", "Requested acreage exceeds this field.")
            data["tool_type"] = None
        if data.get("desired") and data["desired"] < timezone.now():
            self.add_error("desired","Choose a future date.")
        if data.get("desired") and data.get("latest") and data["latest"] <= data["desired"]:
            self.add_error("latest","Choose an end after the start.")
        return data


@require_http_methods(["GET","POST"])
def new_booking(request):
    farmer = farmer_required(request)
    form = BookingForm(farmer, request.POST or None, initial={"service":request.GET.get("service","rotavator")})
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        payload = {**data,"plot":data["plot"].pk if data["plot"] else None,
                   "desired":data["desired"].isoformat(),"latest":data["latest"].isoformat()}

        def apply(actor,target):
            if payload["plot"] and not Plot.objects.filter(pk=payload["plot"],farmer=target).exists():
                raise Problem(404,"not_found","Field unavailable.")
            order = BookingOrder.objects.create(
                farmer=target, phone=target.phone, channel="portal", submitted_by=actor,
            )
            row = Request.objects.create(
                order=order, farmer=target, phone=target.phone, channel="portal",
                plot_id=payload["plot"],
                **{k: v for k, v in data.items() if k not in ("plot", "requested_quantity", "alternative_date")},
                requested_quantity=data.get("requested_quantity"),
                alternative_date=data.get("alternative_date"),
            )
            return row.pk,row.state

        try:
            result = execute(actor_id=request.user.pk, roles={"Farmer"}, token=token(request),
                             action="portal_booking", subject=f"farmer:{farmer.pk}", payload=payload,
                             scope=portal_farmer, apply=apply)
            return redirect(f"/farmer/bookings/{result['id']}/")
        except Problem as exc:
            return form_page(request,"Request equipment",form,exc.data["message"])
    return form_page(request,"Request equipment",form)


def is_booking_editable(row):
    return (
        row.state in ("lead", "queued", "held")
        and not Slot.objects.filter(request=row).exists()
        and not Job.objects.filter(request=row).exists()
        and not (row.parent_id is not None and row.rate is None)
    )


def _booking_initial(row):
    return {
        "service": row.service or "rotavator",
        "plot": row.plot_id if row.service != "tool" else None,
        "crop": (row.crop or "") if row.service != "tool" else "",
        "tool_type": row.tool_type or "",
        "requested_quantity": row.requested_quantity,
        "desired": timezone.localtime(row.desired) if row.desired else None,
        "latest": timezone.localtime(row.latest) if row.latest else None,
        "duration": row.duration or 60,
        "alternative_date": row.alternative_date,
        "note": row.note or "",
    }


def _booking_detail_context(row, farmer, form, *, editing=False, error=""):
    row.cancel_token = uuid4()
    row.can_farmer_cancel = can_farmer_cancel(row)
    blocker = farmer_cancellation_blocker(row)
    editable = is_booking_editable(row)
    edit_blocker = ""
    if not editable:
        if row.parent_id is not None and row.rate is None:
            edit_blocker = "This booking needs dispatch review before it can be edited."
        else:
            edit_blocker = "This booking can no longer be edited. Contact dispatch for help."
    related_jobs = Job.objects.filter(request=row).select_related("machine__resource").order_by("-pk")
    related_charges = Charge.objects.filter(Q(request=row) | Q(job__request=row)).order_by("-pk")
    service_meta = booking_orders.SERVICE_CATALOG_META.get(row.service, {})
    return {
        "bookings": [row],
        "booking": row,
        "detail": True,
        "form": form,
        "editing": bool(editing and editable),
        "editable": editable,
        "edit_blocker": edit_blocker,
        "error": error,
        "service_name": service_meta.get("name", (row.service or "Equipment request").replace("_", " ").title()),
        "service_unit": service_meta.get("unit", "unit"),
        "slots": Slot.objects.filter(request=row, released=None).select_related("resource").order_by("start"),
        "notices": Notice.objects.filter(request=row, kind__in=["confirmation", "change", "cancel"]).order_by("-pk"),
        "related_jobs": related_jobs,
        "related_charges": related_charges,
        "booking_cancelable": row.can_farmer_cancel,
        "cancellation_blocker": blocker,
        "edit_token": uuid4(),
    }


def _save_booking_edit(request, farmer, row):
    form = BookingForm(farmer, request.POST, initial=_booking_initial(row))
    if not form.is_valid():
        return form, "Check the highlighted fields and try again."
    data = form.cleaned_data
    try:
        version = int(request.POST.get("version", ""))
    except ValueError:
        return form, "Reload this booking before saving."

    payload = {
        "service": data["service"],
        "plot": data["plot"].pk if data["plot"] else None,
        "crop": data["crop"],
        "tool_type": data["tool_type"],
        "requested_quantity": str(data["requested_quantity"]) if data.get("requested_quantity") is not None else None,
        "desired": data["desired"].isoformat(),
        "latest": data["latest"].isoformat(),
        "duration": data["duration"],
        "alternative_date": data["alternative_date"].isoformat() if data.get("alternative_date") else None,
        "note": data["note"],
        "version": version,
    }

    def apply(actor, target):
        check_version(target, version)
        if not is_booking_editable(target):
            raise Problem(409, "already_closed", "This booking can no longer be edited.")
        if payload["plot"] and not Plot.objects.filter(pk=payload["plot"], farmer=target.farmer).exists():
            raise Problem(404, "not_found", "Field unavailable.")
        if data["service"] == "tool":
            target.plot_id, target.crop, target.tool_type = None, None, data["tool_type"]
        else:
            target.plot_id, target.crop, target.tool_type = payload["plot"], data["crop"], None
        if target.state == "queued" and target.parent_id is None and data["service"] != "reaper":
            target.rate = Decimal(getattr(business(), data["service"]))
        elif target.parent_id is not None or target.state != "queued":
            target.rate = None
        target.service = data["service"]
        target.desired, target.latest = data["desired"], data["latest"]
        target.duration, target.note = data["duration"], data["note"]
        if target.state == "lead":
            target.travel = 0
        elif target.service == "tool":
            target.travel = 0
        elif target.travel is None:
            target.travel = 30
        target.requested_quantity = data.get("requested_quantity")
        target.alternative_date = data.get("alternative_date")
        if target.requested_quantity is not None:
            rate_val = target.rate
            if rate_val is None and target.service != "reaper":
                rate_val = Decimal(getattr(business(), target.service))
            target.estimated_amount = booking_orders.compute_line_estimate(
                service=target.service,
                quantity=target.requested_quantity,
                duration=target.duration,
                rate=rate_val,
            )
        else:
            target.estimated_amount = None
        target.version += 1
        target.save()
        return target.pk, "updated"

    try:
        execute(
            actor_id=request.user.pk,
            roles={"Farmer"},
            token=token(request),
            action="farmer_booking_update",
            subject=f"request:{row.pk}",
            payload=payload,
            scope=lambda actor: Request.objects.filter(
                pk=row.pk, farmer__user=actor, farmer__temporary_password=False
            ).first(),
            apply=apply,
        )
        return None, ""
    except Problem as exc:
        return form, exc.data["message"]


@require_http_methods(["GET", "POST"])
def edit_booking(request, id):
    farmer = farmer_required(request)
    row = get_object_or_404(cancellable_bookings(bookings_for(farmer)).select_related("order", "plot__village"), pk=id)
    if not is_booking_editable(row):
        raise Problem(409, "already_closed", "This booking can no longer be edited. Contact dispatch for help.")
    if request.method == "GET":
        form = BookingForm(farmer, initial=_booking_initial(row))
        ctx = _booking_detail_context(row, farmer, form, editing=True)
        return page(request, "Booking details", section="bookings", **ctx)
    form, error = _save_booking_edit(request, farmer, row)
    if form is None:
        messages.success(request, "Booking details updated.")
        return redirect(f"/farmer/bookings/{id}/")
    ctx = _booking_detail_context(row, farmer, form, editing=True, error=error)
    return page(request, "Booking details", section="bookings", **ctx)


@require_http_methods(["GET", "POST"])
def bookings(request, id=None):
    farmer = farmer_required(request)
    query = cancellable_bookings(bookings_for(farmer)).select_related("order", "plot__village")
    if id:
        row = get_object_or_404(query, pk=id)
        if request.method == "POST":
            if not is_booking_editable(row):
                raise Problem(409, "already_closed", "This booking can no longer be edited. Contact dispatch for help.")
            form, error = _save_booking_edit(request, farmer, row)
            if form is None:
                messages.success(request, "Booking details updated.")
                return redirect(f"/farmer/bookings/{id}/")
            ctx = _booking_detail_context(row, farmer, form, editing=True, error=error)
            return page(request, "Booking details", section="bookings", **ctx)
        form = BookingForm(farmer, initial=_booking_initial(row))
        ctx = _booking_detail_context(row, farmer, form, editing=(request.GET.get("edit") == "1"))
        return page(request, "Booking details", section="bookings", **ctx)

    q_term = (request.GET.get("q") or "").strip()
    service_filter = request.GET.get("service", "")
    state = request.GET.get("state", "")
    req_from = request.GET.get("req_from", "")
    req_to = request.GET.get("req_to", "")
    sub_from = request.GET.get("sub_from", "")
    sub_to = request.GET.get("sub_to", "")

    if state in {"lead","queued","reserved","held","running","out","done","cancelled"}:
        query = query.filter(state=state)
    if service_filter in {"rotavator", "drill", "combine", "reaper", "tool"}:
        query = query.filter(service=service_filter)
    if q_term:
        q_num = q_term.upper().removeprefix("ORD-").lstrip("#")
        q_filter = Q(service__icontains=q_term) | Q(plot__label__icontains=q_term)
        if q_num.isdigit():
            q_filter |= Q(pk=int(q_num)) | Q(order_id=int(q_num))
        query = query.filter(q_filter)
    for raw_d, lookup in ((req_from, "desired__date__gte"), (req_to, "desired__date__lte"),
                          (sub_from, "created_at__date__gte"), (sub_to, "created_at__date__lte")):
        if raw_d:
            try:
                query = query.filter(**{lookup: date.fromisoformat(raw_d)})
            except ValueError:
                pass

    orders_qs = BookingOrder.objects.filter(farmer=farmer).prefetch_related(
        Prefetch("request_set", queryset=Request.objects.select_related("plot").order_by("pk"))
    ).order_by("-created_at", "-pk")
    order_cards = []
    for order in orders_qs:
        lines = list(order.request_set.all())
        if not lines:
            continue
        if state and not any(l.state == state for l in lines):
            continue
        if service_filter and not any(l.service == service_filter for l in lines):
            continue
        if q_term:
            q_match = q_term.casefold() in f"ord-{order.pk:06d}".casefold() or any(
                q_term.casefold() in f"#{l.pk} {l.service or ''} {l.plot.label if l.plot else ''}".casefold()
                for l in lines
            )
            if not q_match:
                continue
        summary = booking_orders.summarize_order(order, lines)
        if req_from and (not summary["max_date"] or summary["max_date"] < date.fromisoformat(req_from)):
            continue
        if req_to and (not summary["min_date"] or summary["min_date"] > date.fromisoformat(req_to)):
            continue
        if sub_from and timezone.localdate(order.created_at) < date.fromisoformat(sub_from):
            continue
        if sub_to and timezone.localdate(order.created_at) > date.fromisoformat(sub_to):
            continue
        order_cards.append({**summary, "lines": lines})

    states = [(key, key.replace("_", " ").title()) for key in
              ("lead", "queued", "reserved", "held", "running", "out", "done", "cancelled")]
    page_obj = Paginator(query, 25).get_page(request.GET.get("page"))
    for row in page_obj:
        row.cancel_token = uuid4()
        row.can_farmer_cancel = can_farmer_cancel(row)
    return page(request,"My bookings",section="bookings",bookings=page_obj,
                booking_states=states, orders=order_cards[:50],
                filters={"q": q_term, "service": service_filter, "state": state,
                         "req_from": req_from, "req_to": req_to,
                         "sub_from": sub_from, "sub_to": sub_to})


@require_http_methods(["POST"])
def cancel_booking(request, id):
    """Cancel an eligible owned request under the same gate as dispatch writes."""
    farmer = farmer_required(request)
    reason = request.POST.get("reason", "").strip()
    if len(reason) > 255 or any(ord(character) < 32 or ord(character) == 127 for character in reason):
        messages.error(request, "Enter a cancellation reason of 255 characters or fewer.")
        return redirect(f"/farmer/bookings/{id}/")
    try:
        version = int(request.POST.get("version", ""))
    except (TypeError, ValueError):
        messages.error(request, "Refresh the booking and try again.")
        return redirect(f"/farmer/bookings/{id}/")
    if version < 1:
        messages.error(request, "Refresh the booking and try again.")
        return redirect(f"/farmer/bookings/{id}/")

    payload = {"version": version, "reason": reason}

    def apply(actor, row):
        return cancel_farmer(row, actor, version, reason)

    try:
        execute(actor_id=request.user.pk, roles={"Farmer"}, token=token(request),
                action="farmer_booking_cancel", subject=f"request:{id}", payload=payload,
                scope=lambda actor: Request.objects.filter(
                    pk=id, farmer__user=actor, farmer__temporary_password=False).first(),
                apply=apply)
    except Problem as exc:
        if exc.status == 404:
            return exc.response()
        messages.error(request, exc.data["message"])
        return redirect(f"/farmer/bookings/{id}/")
    messages.success(request, f"Booking #{id} was cancelled.")
    return redirect(f"/farmer/bookings/{id}/")


@require_GET
def tools(request):
    farmer = farmer_required(request)
    rentals = bookings_for(farmer).filter(service="tool")
    return page(request, "Tool history", section="tools",
                bookings=Paginator(rentals, 25).get_page(request.GET.get("page")))


@require_GET
def jobs(request, id=None):
    farmer = farmer_required(request)
    query = Job.objects.filter(request__farmer=farmer).defer("photo").select_related("request","machine__resource")
    if id:
        return page(request, "Job details", section="jobs", job=get_object_or_404(query, pk=id), detail=True)
    confirmations = list(
        CompletionConfirmation.objects.filter(request__farmer=farmer)
        .select_related("request", "submitted_by", "confirmed_by")
        .order_by("-submitted_at", "-pk")
    )
    pending_confirmations = [c for c in confirmations if c.status == "pending_confirmation"]
    completed_confirmations = [c for c in confirmations if c.status == "confirmed"]
    return page(
        request, "My jobs", section="jobs", jobs=query.order_by("-pk"),
        pending_confirmations=pending_confirmations,
        completed_confirmations=completed_confirmations,
    )


@require_GET
def proof(request,id):
    farmer = farmer_required(request)
    visit = get_object_or_404(Job.objects.select_related("request"),pk=id,request__farmer=farmer,
                              state="signed",photo__isnull=False)
    return HttpResponse(bytes(visit.photo),content_type="image/jpeg")


class IssueForm(forms.Form):
    kind = forms.ChoiceField(choices=[("cancel","Request cancellation"),("reschedule","Request rescheduling"),
                                     ("booking","Booking issue"),("billing","Billing issue"),("equipment","Equipment issue")])
    detail = forms.CharField(max_length=255, widget=forms.Textarea)


class FarmerProfileForm(forms.Form):
    version = forms.IntegerField(widget=forms.HiddenInput)
    name = forms.CharField(max_length=255, label="Full name")
    address = forms.CharField(max_length=255, required=False, widget=forms.Textarea(attrs={"rows": 3}))

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if len(name) < 2:
            raise forms.ValidationError("Enter your full name.")
        return name


class FarmerLanguageForm(forms.Form):
    version = forms.IntegerField(widget=forms.HiddenInput)
    language = forms.ChoiceField(choices=[("en", "English"), ("hi", "हिन्दी")],
                                 label="Preferred language")


def support_status(item):
    # FarmerIssue only supports pending and resolved today; don't imply other workflow states.
    return "Resolved" if item.resolved else "Pending staff review"


def profile_metrics(farmer):
    from django.db.models import Sum

    _, _, billed, paid = financial(farmer)
    bookings = bookings_for(farmer)
    plots = Plot.objects.filter(farmer=farmer)
    area = plots.aggregate(total=Sum("acres"))["total"] or Decimal("0.000000")
    return {
        "fields": plots.count(),
        "area": area,
        "active_bookings": bookings.filter(state__in=("lead", "queued", "held", "reserved", "running", "out")).count(),
        "completed_jobs": Job.objects.filter(request__farmer=farmer, state="signed").count(),
        "billed": billed,
        "outstanding": billed - paid,
    }


@require_http_methods(["GET","POST"])
def issue(request, id=None):
    farmer = farmer_required(request)
    row = get_object_or_404(bookings_for(farmer), pk=id) if id else None
    form = IssueForm(request.POST or None, initial={"kind": request.GET.get("kind", "")})
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        def apply(actor,target):
            booking = Request.objects.filter(pk=id,farmer=target).first() if id else None
            if id and booking is None:
                raise Problem(404,"not_found","Booking unavailable.")
            if data["kind"] in ("cancel","reschedule") and (
                    not booking or booking.state not in ("lead","queued","held","reserved")):
                raise Problem(409,"already_started","Only upcoming bookings may be changed.")
            item = FarmerIssue.objects.create(farmer=target,request=booking,**data)
            return item.pk,"submitted"
        try:
            execute(actor_id=request.user.pk,roles={"Farmer"},token=token(request),
                    action="farmer_issue",subject=f"farmer:{farmer.pk}",payload={**data,"booking":id},
                    scope=portal_farmer,apply=apply)
            return redirect("/farmer/profile/")
        except Problem as exc:
            return form_page(request,"Contact dispatch",form,exc.data["message"])
    return form_page(request,"Contact dispatch",form)


@require_GET
def issue_detail(request, id):
    farmer = farmer_required(request)
    item = get_object_or_404(
        FarmerIssue.objects.filter(farmer=farmer).select_related("request__plot"), pk=id
    )
    related_job = Job.objects.filter(request_id=item.request_id, request__farmer=farmer).order_by("-pk").first() if item.request_id else None
    related_charge = charges_for(farmer).filter(
        Q(request_id=item.request_id) | Q(job__request_id=item.request_id)
    ).order_by("-created_at", "-pk").first() if item.request_id else None
    return page(request, "Support request", section="profile", support_detail=item,
                support_status=support_status(item), related_job=related_job,
                related_charge=related_charge, detail=True)


@require_GET
def bills(request, id=None):
    farmer = farmer_required(request)
    charges,receipts,billed,paid = financial(farmer)
    if id:
        charge = get_object_or_404(charges, pk=id)
        invoice = invoice_data(charge)
        return page(request, "Invoice details", section="bills", invoice=invoice,
                    receipts=invoice["receipts"], detail=True)
    allowed = {"q", "status", "from", "to", "sort", "page"}
    if (set(request.GET) - allowed
            or any(len(request.GET.getlist(key)) != 1 for key in request.GET)
            or any(len(value) > 120 for value in request.GET.values())):
        raise Problem(400, "malformed", "Check the invoice filters.")
    rows = invoice_rows(charges)
    totals = farmer_billing.summary(rows)
    query = request.GET.get("q", "").strip().casefold()
    status = request.GET.get("status", "")
    if status and status not in {"Paid", "Partially paid", "Unpaid", "Overdue", "Written off"}:
        raise Problem(400, "malformed", "Choose a valid payment status.")
    has_date_filter = bool(request.GET.get("from") or request.GET.get("to"))
    period = parse_period(request) if has_date_filter else None
    if has_date_filter and period is None:
        raise Problem(400, "malformed", "Choose a valid invoice date range.")
    if query:
        rows = [row for row in rows if query in " ".join((
            row["invoice_number"], row["description"], row["booking_number"],
            row["job_number"] or "", row["status"],
        )).casefold()]
    if status == "Overdue":
        rows = [row for row in rows if row.get("is_overdue") or row["status"] == "Overdue"]
    elif status:
        rows = [row for row in rows if row["status"] == status]
    if period:
        start, end = period
        rows = [row for row in rows if start <= row["invoice_date"] <= end]
    sorting = request.GET.get("sort", "newest")
    sorters = {"newest": lambda row: (row["charge"].created_at, row["charge"].pk),
               "oldest": lambda row: (row["charge"].created_at, row["charge"].pk),
               "amount_high": lambda row: (row["total"], row["charge"].created_at),
               "amount_low": lambda row: (row["total"], row["charge"].created_at),
               "due_high": lambda row: (row["due"], row["charge"].created_at)}
    if sorting not in sorters:
        raise Problem(400, "malformed", "Choose a valid invoice sort order.")
    rows.sort(key=sorters[sorting], reverse=sorting in ("newest", "amount_high", "due_high"))
    page_number = request.GET.get("page", "1")
    if not page_number.isascii() or not page_number.isdigit() or not 1 <= int(page_number) <= 2**31 - 1:
        raise Problem(400, "malformed", "Choose a valid invoice page.")
    page_obj = Paginator(rows, 25).get_page(page_number)
    return page(request, "Bills & payments", section="bills", invoices=page_obj,
                summary=totals, receipts=receipts.order_by("-created_at", "-pk")[:25],
                filters={"q": request.GET.get("q", ""), "status": status, "sort": sorting,
                         "from": request.GET.get("from", ""), "to": request.GET.get("to", "")})


def receipt_data(receipt, farmer):
    invoice = invoice_data(receipt.charge)
    return {"receipt": receipt, "invoice": invoice, "farmer": farmer,
            "receipt_number": f"REC-{receipt.pk:06d}", "amount": receipt.amount,
            "method": {"cash": "Cash", "upi": "UPI", "razorpay_test": "Razorpay Test"}.get(receipt.method, receipt.method.title()),
            "payment_date": timezone.localdate(receipt.created_at)}


@require_GET
def receipt_detail(request, id):
    farmer = farmer_required(request)
    receipt = get_object_or_404(Receipt.objects.filter(charge__in=charges_for(farmer))
                                .select_related("charge"), pk=id)
    data = receipt_data(receipt, farmer)
    return page(request, "Payment receipt", section="bills", document_kind="receipt",
                document=data, detail=True)


@require_GET
def invoice_pdf(request, id):
    from .invoice_pdf import build_invoice_pdf
    farmer = farmer_required(request)
    charge = get_object_or_404(charges_for(farmer), pk=id)
    invoice = invoice_data(charge)
    business = farmer_billing.business_info()
    pdf_bytes = build_invoice_pdf(invoice, business)
    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="Dharti_Invoice_{invoice["invoice_number"]}.pdf"'
    return resp


@require_GET
def receipt_pdf(request, id):
    farmer = farmer_required(request)
    receipt = get_object_or_404(Receipt.objects.filter(charge__in=charges_for(farmer))
                                .select_related("charge"), pk=id)
    data = receipt_data(receipt, farmer)
    return pdf_response(f"{data['receipt_number']}.pdf", data["receipt_number"],
                        receipt_pdf_sections(data, farmer_billing.business_info()),
                        footer="Dharti Agri Rentals · Payment receipt")


def statement_context(request, farmer):
    period = parse_period(request)
    if period is None:
        raise Problem(400, "malformed", "Choose a valid account statement period.")
    statement = statement_data(farmer, *period)
    return statement


@require_GET
def farmer_statement(request):
    farmer = farmer_required(request)
    statement = statement_context(request, farmer)
    return page(request, "Statement of account", section="bills", statement=statement)


@require_GET
def farmer_statement_pdf(request):
    farmer = farmer_required(request)
    statement = statement_context(request, farmer)
    sections = statement_pdf_sections(statement, farmer_billing.business_info())
    filename = f"STATEMENT-{statement['start'].isoformat()}-{statement['end'].isoformat()}.pdf"
    return pdf_response(filename, "Statement of account", sections, footer="Dharti Agri Rentals · Statement")


@require_GET
def farmer_statement_csv(request):
    import csv
    from io import StringIO
    farmer = farmer_required(request)
    statement = statement_context(request, farmer)
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Date", "Type", "Reference", "Description", "Debit INR", "Credit INR", "Balance INR"])
    for row in statement["transactions"]:
        writer.writerow([
            row["at"].strftime("%Y-%m-%d"), row["kind"], row["reference"],
            row["description"], f"{row['charge']:.2f}", f"{row['payment']:.2f}", f"{row['balance']:.2f}",
        ])
    writer.writerow([])
    writer.writerow(["Opening balance", f"{statement['opening']:.2f}"])
    writer.writerow(["Total debits", f"{statement['charges']:.2f}"])
    writer.writerow(["Total credits", f"{statement['payments']:.2f}"])
    writer.writerow(["Closing outstanding", f"{statement['closing']:.2f}"])
    resp = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="STATEMENT-{statement["start"].isoformat()}-{statement["end"].isoformat()}.csv"'
    return resp


def pdf_money(value):
    return "INR " + f"{value:,.2f}"


def invoice_pdf_sections(invoice, office):
    farmer = invoice["farmer"]
    return [
        ("brand", office["name"], f"Contact: {office['phone'] or '—'}"),
        ("title", f"INVOICE · {invoice['invoice_number']}"),
        ("paragraph", f"Invoice date: {invoice['invoice_date']:%d %b %Y}    Due date: {invoice['due_date']:%d %b %Y}" if invoice["due_date"] else f"Invoice date: {invoice['invoice_date']:%d %b %Y}    Due date: Not set", "Small"),
        ("paragraph", f"Payment status: {invoice['status']}"),
        ("title", "Billed to"),
        ("paragraph", f"{farmer.name if farmer else 'Farmer'} · {farmer.phone if farmer else '—'} · {farmer.village.name if farmer else '—'}"),
        ("paragraph", f"Field: {invoice['request'].plot.label if invoice['request'] and invoice['request'].plot else '—'} · Booking {invoice['booking_number']} · {invoice['job_number'] or ''}"),
        ("table", ["Service", "Quantity", "Rate", "Line total"], [[
            invoice["description"], f"{invoice['quantity']} {invoice['unit']}",
            pdf_money(invoice["rate"]), pdf_money(invoice["total"]),
        ]], [75*mm, 35*mm, 35*mm, 35*mm]),
        ("summary", [("Subtotal", pdf_money(invoice["subtotal"])), ("Discount", pdf_money(invoice["discount"])),
                     ("Tax", pdf_money(invoice["tax"])), ("Invoice total", pdf_money(invoice["total"])),
                     ("Paid", pdf_money(invoice["paid"])), ("Outstanding", pdf_money(invoice["due"]))]),
        ("title", "Payment history"),
        ("table", ["Receipt", "Date", "Method", "Reference", "Amount"], [[
            f"REC-{r.pk:06d}", timezone.localdate(r.created_at).strftime("%d %b %Y"),
            r.method.replace("_", " ").title(), r.reference or "—", pdf_money(r.amount),
        ] for r in invoice["receipts"]] or [["No payments received", "", "", "", "INR 0.00"]],
            [32*mm, 31*mm, 34*mm, 48*mm, 35*mm]),
        ("paragraph", "Online payments use test mode. Keep this invoice for your records.", "Small"),
    ]


def receipt_pdf_sections(data, office):
    farmer = data["farmer"]
    return [
        ("brand", office["name"], f"Contact: {office['phone'] or '—'}"),
        ("title", f"PAYMENT RECEIPT · {data['receipt_number']}"),
        ("paragraph", f"Payment date: {data['payment_date']:%d %b %Y}"),
        ("title", "Received from"),
        ("paragraph", f"{farmer.name} · {farmer.phone} · {farmer.village.name}, {farmer.village.district}"),
        ("table", ["Invoice", "Payment method", "Transaction reference", "Amount received"], [[
            data["invoice"]["invoice_number"], data["method"], data["receipt"].reference or "—",
            pdf_money(data["amount"]),
        ]], [42*mm, 40*mm, 60*mm, 38*mm]),
        ("summary", [("Receipt amount", pdf_money(data["amount"])),
                     ("Invoice total", pdf_money(data["invoice"]["total"])),
                     ("Invoice balance after this payment", pdf_money(data["invoice"]["due"]))]),
        ("paragraph", "This receipt records one payment. It is separate from the invoice.", "Small"),
    ]


def statement_pdf_sections(statement, office):
    farmer = statement["farmer"]
    rows = [[item["at"].strftime("%d %b %Y"), item["kind"], item["reference"], item["description"],
             pdf_money(item["charge"]), pdf_money(item["payment"]), pdf_money(item["balance"])]
            for item in statement["transactions"]]
    return [
        ("brand", office["name"], f"Contact: {office['phone'] or '—'}"),
        ("title", "STATEMENT OF ACCOUNT"),
        ("paragraph", f"{farmer.name} · {farmer.phone} · {farmer.village.name}, {farmer.village.district}"),
        ("paragraph", f"Period: {statement['start']:%d %b %Y} to {statement['end']:%d %b %Y}"),
        ("table", ["Date", "Type", "Reference", "Description", "Charges", "Payments", "Balance"],
            rows or [["—", "—", "—", "No transactions", "INR 0.00", "INR 0.00", pdf_money(statement["opening"])]],
            [20*mm, 20*mm, 27*mm, 43*mm, 24*mm, 24*mm, 24*mm]),
        ("summary", [("Opening balance", pdf_money(statement["opening"])),
                     ("Total charges", pdf_money(statement["charges"])),
                     ("Total payments", pdf_money(statement["payments"])),
                     ("Closing outstanding", pdf_money(statement["closing"]))]),
    ]


@require_http_methods(["GET","POST"])
def profile(request):
    farmer = farmer_required(request)
    profile_form = FarmerProfileForm(request.POST if request.POST.get("action") == "save_profile" else None, initial={
        "version": farmer.version, "name": farmer.name, "address": farmer.address,
    })
    preference_form = FarmerLanguageForm(request.POST if request.POST.get("action") == "save_language" else None, initial={
        "version": farmer.version, "language": farmer.language,
    })
    if request.method == "POST":
        action = request.POST.get("action")
        expected = ({"token", "action", "version", "name", "address"}
                    if action == "save_profile" else
                    {"token", "action", "version", "language"}
                    if action == "save_language" else set())
        keys_without_csrf = set(request.POST) - {"csrfmiddlewaretoken"}
        if not expected or keys_without_csrf != expected or any(
                len(request.POST.getlist(key)) != 1 for key in request.POST):
            raise Problem(400, "malformed", "Reload the profile form and try again.")
        form = profile_form if action == "save_profile" else preference_form
        if form.is_valid():
            data = form.cleaned_data
            def apply(actor, target):
                check_version(target, data["version"])
                fields = ["version"]
                if action == "save_profile":
                    target.name, target.address = data["name"], data["address"]
                    fields.extend(["name", "address"])
                else:
                    target.language = data["language"]
                    fields.append("language")
                target.version += 1
                target.save(update_fields=fields)
                return target.pk, "updated"
            execute(actor_id=request.user.pk, roles={"Farmer"}, token=token(request),
                    action="farmer_profile_update" if action == "save_profile" else "farmer_language_update",
                    subject=f"farmer:{farmer.pk}", payload=data,
                    scope=portal_farmer, apply=apply)
            messages.success(request, "Profile details saved." if action == "save_profile"
                             else "Language preference saved.")
            return redirect("/farmer/profile/")

    issues = FarmerIssue.objects.filter(farmer=farmer).select_related("request").order_by("-pk")[:100]
    for item in issues:
        item.display_status = support_status(item)
        item.updated_at = item.resolved or item.created_at
    initials = "".join(part[0] for part in farmer.name.split()[:2]).upper() or "F"
    return page(request, "My profile", section="profile", profile_form=profile_form,
                preference_form=preference_form,
                profile_token=uuid4(), issues=issues, metrics=profile_metrics(farmer),
                initials=initials, account_active=request.user.is_active,
                last_login=request.user.last_login,
                edit_open=(request.POST.get("action") == "save_profile" or request.GET.get("edit") == "1"))


@require_GET
def help_page(request):
    return render(request,"farmer_help.html",{"office":business()})
