"""Operations exposed to the authenticated farmer only."""
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4
from django import forms
from django.core.paginator import Paginator
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from field.models import Job
from ledger.models import Charge, Receipt
from shared.commands import execute, check_version
from shared.errors import Problem
from . import intake
from .catalog import business
from .farmer_views import farmer_required, form_page, portal_farmer, token
from .models import Farmer, FarmerIssue, Plot, Request, Slot, Village, Notice


LABELS = {"rotavator":"Tractor + Rotavator", "drill":"Seed Drill", "combine":"Combine Harvester",
          "reaper":"Straw Reaper", "tool":"Small Tools"}


def equipment_options():
    rates = business()
    return [{"key": key, "name": label, "rate": getattr(rates, key, None),
             "unit": {"rotavator": "hour", "tool": "day"}.get(key, "acre"),
             "availability": "Rate to be confirmed" if getattr(rates, key, None) is None
             else "Available subject to dispatch confirmation"}
            for key, label in LABELS.items()]


def bookings_for(farmer):
    return Request.objects.filter(farmer=farmer).select_related("plot").order_by("-pk")


def charges_for(farmer):
    # Job association is authoritative for historical charges from before ledger expansion.
    return Charge.objects.filter(job__request__farmer=farmer).select_related("job__request")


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


@require_GET
def equipment(request):
    return redirect("/farmer/bookings/batch/")


class PlotForm(forms.Form):
    label = forms.CharField(max_length=255)
    village = forms.ModelChoiceField(Village.objects.order_by("district","name"))
    original = forms.DecimalField(min_value=Decimal("0.000001"), max_digits=16, decimal_places=6)
    unit = forms.ChoiceField(choices=[("acre","Acres"),("bigha","Bigha")])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["village"].label_from_instance = lambda v:f"{v.name}, {v.district}"


@require_GET
def plots(request):
    farmer = farmer_required(request)
    return page(request, "My fields", section="plots", plots=Plot.objects.filter(farmer=farmer).select_related("village"))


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
            return form_page(request,"Edit field",form,exc.data["message"])
    return form_page(request,"Edit field",form)


class BookingForm(forms.Form):
    service = forms.ChoiceField(choices=list(LABELS.items()))
    plot = forms.ModelChoiceField(Plot.objects.none(), required=False)
    crop = forms.CharField(max_length=255, required=False)
    tool_type = forms.ChoiceField(choices=[("","—"),("SPR","Sprayer"),("PMP","Water pump")], required=False)
    desired = forms.DateTimeField(widget=forms.DateTimeInput(attrs={"type":"datetime-local"}))
    latest = forms.DateTimeField(widget=forms.DateTimeInput(attrs={"type":"datetime-local"}))
    duration = forms.IntegerField(min_value=1,max_value=43200,label="Estimated duration in minutes (1440 = one day)")
    note = forms.CharField(max_length=255, required=False, widget=forms.Textarea)

    def __init__(self, farmer, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["plot"].queryset = Plot.objects.filter(farmer=farmer)
        self.fields["plot"].label_from_instance = lambda p:f"{p.label} · {p.acres} ac"

    def clean(self):
        data = super().clean()
        if data.get("service") == "tool":
            if not data.get("tool_type"):
                self.add_error("tool_type","Choose a tool.")
            data["plot"],data["crop"] = None,None
        else:
            if not data.get("plot") or not data.get("crop"):
                self.add_error("plot","Choose your field and crop.")
            data["tool_type"] = None
        if data.get("desired") and data["desired"] < timezone.now():
            self.add_error("desired","Choose a future date.")
        if data.get("desired") and data.get("latest") and data["latest"] <= data["desired"]:
            self.add_error("latest","Choose an end after the start.")
        return data


@require_http_methods(["GET", "POST"])
def batch_booking(request):
    farmer = farmer_required(request)
    selected = list(dict.fromkeys(request.POST.getlist("service")))
    if request.method == "GET":
        selected = [key for key in request.GET.getlist("service") if key in LABELS]
    selected = selected[:len(LABELS)]
    if any(key not in LABELS for key in selected):
        return page(request, "Request equipment", section="batch", forms=[], services=equipment_options(),
                    error="Choose equipment first.")
    forms_by_service = [(key, BookingForm(farmer, request.POST if request.method == "POST" else None,
                                         prefix=key, initial={"service": key}))
                        for key in selected]
    for key, form in forms_by_service:
        form.fields["service"].widget = forms.HiddenInput()
    if request.method == "POST" and all(form.is_valid() for _, form in forms_by_service):
        if any(form.cleaned_data["service"] != key for key, form in forms_by_service):
            raise Problem(400, "malformed", "Equipment selection changed.")
        payload = [{**form.cleaned_data, "plot": form.cleaned_data["plot"].pk
                    if form.cleaned_data["plot"] else None,
                    "desired": form.cleaned_data["desired"].isoformat(),
                    "latest": form.cleaned_data["latest"].isoformat()}
                   for _, form in forms_by_service]
        reference = uuid4()
        def apply(actor, target):
            for item in payload:
                if item["plot"] and not Plot.objects.filter(pk=item["plot"], farmer=target).exists():
                    raise Problem(404, "not_found", "Field unavailable.")
            ids = []
            for (_, form), item in zip(forms_by_service, payload):
                data = form.cleaned_data
                row = Request.objects.create(farmer=target, phone=target.phone, channel="portal",
                                             booking_reference=reference, plot_id=item["plot"],
                                             **{key: value for key, value in data.items() if key != "plot"})
                ids.append(row.pk)
            return ids[0], "lead"
        try:
            result = execute(actor_id=request.user.pk, roles={"Farmer"}, token=token(request),
                             action="portal_batch_booking", subject=f"farmer:{farmer.pk}",
                             payload=payload, scope=portal_farmer, apply=apply)
            return redirect(f"/farmer/bookings/?reference={Request.objects.get(pk=result['id']).booking_reference}")
        except Problem as exc:
            return page(request, "Request equipment", section="batch", forms=forms_by_service,
                        error=exc.data["message"], batch_token=request.POST.get("token"))
    return page(request, "Request equipment", section="batch", forms=forms_by_service,
                services=equipment_options(),
                batch_token=request.POST.get("token") or uuid4())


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
            row = Request.objects.create(farmer=target, phone=target.phone, channel="portal",
                                         plot_id=payload["plot"], **{k:v for k,v in data.items() if k!="plot"})
            return row.pk,row.state

        try:
            result = execute(actor_id=request.user.pk, roles={"Farmer"}, token=token(request),
                             action="portal_booking", subject=f"farmer:{farmer.pk}", payload=payload,
                             scope=portal_farmer, apply=apply)
            return redirect(f"/farmer/bookings/{result['id']}/")
        except Problem as exc:
            return form_page(request,"Request equipment",form,exc.data["message"])
    return form_page(request,"Request equipment",form)


@require_GET
def bookings(request, id=None):
    farmer = farmer_required(request)
    query = bookings_for(farmer)
    if id:
        row = get_object_or_404(query,pk=id)
        return page(request,"Booking details",section="bookings", bookings=[row], detail=True,
                    slots=Slot.objects.filter(request=row,released=None).order_by("start"),
                    notices=Notice.objects.filter(request=row,kind__in=["confirmation","change","cancel"]).order_by("-pk"))
    state = request.GET.get("state")
    if state in {"lead","queued","reserved","held","running","out","done","cancelled"}:
        query = query.filter(state=state)
    reference = request.GET.get("reference")
    if reference:
        from uuid import UUID
        try:
            query = query.filter(booking_reference=UUID(reference))
        except ValueError:
            raise Problem(400, "malformed", "Invalid booking reference.") from None
    return page(request,"My bookings",section="bookings",bookings=Paginator(query,25).get_page(request.GET.get("page")))


@require_GET
def tools(request):
    farmer = farmer_required(request)
    rentals = bookings_for(farmer).filter(service="tool")
    return page(request, "Tool history", section="tools",
                bookings=Paginator(rentals, 25).get_page(request.GET.get("page")))


@require_GET
def jobs(request):
    farmer = farmer_required(request)
    query = Job.objects.filter(request__farmer=farmer).defer("photo").select_related("request","machine__resource")
    return page(request,"My jobs",section="jobs",jobs=query.order_by("-pk"))


@require_GET
def proof(request,id):
    farmer = farmer_required(request)
    visit = get_object_or_404(Job,pk=id,request__farmer=farmer,state="signed",photo__isnull=False)
    return HttpResponse(bytes(visit.photo),content_type="image/jpeg")


class IssueForm(forms.Form):
    kind = forms.ChoiceField(choices=[("cancel","Request cancellation"),("reschedule","Request rescheduling"),
                                     ("booking","Booking issue"),("billing","Billing issue"),("equipment","Equipment issue")])
    detail = forms.CharField(max_length=255, widget=forms.Textarea)


@require_http_methods(["GET","POST"])
def issue(request, id=None):
    farmer = farmer_required(request)
    row = get_object_or_404(bookings_for(farmer), pk=id) if id else None
    form = IssueForm(request.POST or None)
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
def bills(request):
    farmer = farmer_required(request)
    charges,receipts,billed,paid = financial(farmer)
    rows = charges.annotate(paid=Sum("receipt__amount",default=0)).order_by("-pk")
    rows = list(rows)
    for row in rows:
        row.due = row.amount-row.paid
        row.display_unit = "hour" if row.job.request.service == "rotavator" else "acre"
    return page(request,"Bills & payments",section="bills",charges=rows,
                receipts=receipts.order_by("-pk"),billed=billed,paid=paid,due=billed-paid)


@require_http_methods(["GET","POST"])
def profile(request):
    farmer = farmer_required(request)
    if request.method == "POST":
        language = request.POST.get("language")
        if language not in ("en","hi"):
            raise Problem(422,"invalid_language","Select English or Hindi.")
        def apply(actor,target):
            target.language = language
            target.save(update_fields=["language"])
            return target.pk,"updated"
        execute(actor_id=request.user.pk,roles={"Farmer"},token=token(request),action="farmer_profile",
                subject=f"farmer:{farmer.pk}",payload={"language":language},scope=portal_farmer,apply=apply)
        return redirect("/farmer/profile/")
    from uuid import uuid4
    return page(request,"My profile",section="profile",profile_token=uuid4(),issues=FarmerIssue.objects.filter(farmer=farmer).order_by("-pk"))


@require_GET
def help_page(request):
    return render(request,"farmer_help.html",{"office":business()})
