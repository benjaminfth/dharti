"""Role-scoped public registration, staff review and farmer self-service."""
from datetime import timedelta
from uuid import UUID, uuid4

from django import forms
from django.contrib.auth import logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_http_methods

from shared.commands import execute
from shared.errors import Problem
from shared.permissions import require_role
from . import farmer_accounts as accounts
from .catalog import business
from .models import Farmer, FarmerIssue, FarmerRegistration, Village


def token(request):
    try:
        return UUID(request.POST["token"])
    except (KeyError, ValueError):
        raise Problem(400, "malformed", "Reload the form.") from None


def form_page(request, title, form, error="", **context):
    context.setdefault("public", False)
    context["form_base"] = ("auth_base.html" if context["public"] else
                            "staff_workspace.html" if request.path.startswith("/board/") else
                            "farmer_base.html")
    if "back_url" not in context:
        if context["public"]:
            context["back_url"] = "/login/"
        elif context.get("app"):
            context["back_url"] = "/board/farmer-registrations/"
        elif request.path.startswith("/board/farmer-issues/"):
            context["back_url"] = "/board/farmer-issues/"
        elif request.path.startswith("/board/farmers/"):
            context["back_url"] = "/board/farmers/"
        else:
            context["back_url"] = "/login/"
    return render(request, "farmer_form.html", dict(title=title, form=form, error=error,
                  token=request.POST.get("token", uuid4()), **context))


def identity(data):
    return {**data, "village": data["village"].pk if data["village"] else None}


def portal_farmer(actor):
    require_role(actor, {"Farmer"})
    return Farmer.objects.filter(user=actor).select_related("village").first()


def farmer_required(request):
    farmer = portal_farmer(request.user)
    if not farmer:
        raise Problem(403, "forbidden", "Portal account unavailable.")
    if farmer.temporary_password:
        raise Problem(403, "password_required", "Change your temporary password first.")
    return farmer


@require_http_methods(["GET", "POST"])
@sensitive_post_parameters()
def register(request):
    form = accounts.RegistrationForm(request.POST or None)
    if request.method == "GET":
        request.session["registration_token"] = str(uuid4())
        return form_page(request, "Farmer registration", form,
                         public=True, registration_token=request.session["registration_token"])
    ref = token(request)
    if str(ref) != request.session.get("registration_token"):
        raise Problem(400, "malformed", "Reload the registration form.")
    if form.is_valid():
        try:
            if FarmerRegistration.objects.filter(phone=form.cleaned_data["phone"],
                    created_at__gte=timezone.now()-timedelta(hours=1)).exclude(reference=ref).count() >= 5:
                raise Problem(429, "rate_limited", "Please contact the rental office.")
            source_hash = salted_hmac("registration-ip", request.META.get("REMOTE_ADDR", ""),
                                      algorithm="sha256").hexdigest()
            app = accounts.submit(form.cleaned_data, ref, source_hash)
        except Problem as exc:
            return form_page(request, "Farmer registration", form, exc.data["message"], public=True)
        request.session["registration_submitted"] = str(app.reference)
        return redirect("/farmer/registration/submitted/")
    return form_page(request, "Farmer registration", form, public=True)


@require_GET
def submitted(request):
    app = get_object_or_404(FarmerRegistration, reference=request.session.get("registration_submitted", uuid4()))
    return render(request, "farmer_submitted.html", {"app": app, "office": business()})


@require_GET
def directory(request):
    require_role(request.user, "DO")
    query = Farmer.objects.select_related("village", "user").order_by("name", "pk")
    term = request.GET.get("q", "")[:255]
    if term:
        query = query.filter(Q(name__icontains=term) | Q(phone__icontains=term) | Q(village__name__icontains=term))
    status = request.GET.get("status")
    if status == "active":
        query = query.filter(user__is_active=True)
    if status == "disabled":
        query = query.filter(user__isnull=True)
    if status == "suspended":
        query = query.filter(user__is_active=False)
    return render(request, "farmer_directory.html", {
        "page": Paginator(query, 25).get_page(request.GET.get("page")), "q": term, "status": status,
        "total": Farmer.objects.count(), "active": Farmer.objects.filter(user__is_active=True).count(),
        "pending": FarmerRegistration.objects.filter(state__in=["pending","review"]).count(),
        "disabled": Farmer.objects.filter(user__isnull=True).count(),
    })


class StaffCreate(accounts.RegistrationForm):
    enable = forms.BooleanField(required=False, label="Enable portal access after identity verification")
    username = forms.CharField(max_length=150, required=False)
    password = forms.CharField(max_length=255, required=False, widget=forms.PasswordInput, strip=False)
    confirmation = forms.CharField(max_length=255, required=False, widget=forms.PasswordInput, strip=False)

    def clean(self):
        data = super().clean()
        if not data.get("village"):
            self.add_error("village", "Select a verified village.")
        if data.get("enable"):
            credentials = accounts.Credentials(self.data)
            if not credentials.is_valid():
                for field, errors in credentials.errors.items():
                    for error in errors:
                        self.add_error(field, error)
        return data


class AccountAction(accounts.Credentials):
    version = forms.IntegerField(widget=forms.HiddenInput)
    verified = forms.BooleanField(label="I have verified the farmer's identity")


class StateAction(forms.Form):
    version = forms.IntegerField(widget=forms.HiddenInput)
    verified = forms.BooleanField(label="I have verified the farmer's identity")


@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def manage(request, action, id=None):
    require_role(request.user, "DO")
    if action not in ("create", "enable", "reset", "suspend", "reactivate"):
        raise Problem(404, "not_found", "Action unavailable.")
    farmer = get_object_or_404(Farmer, pk=id) if id else None
    if (action == "create") != (farmer is None):
        raise Problem(404, "not_found", "Action unavailable.")
    klass = StaffCreate if action == "create" else AccountAction if action in ("enable","reset") else StateAction
    form = klass(request.POST or None, initial={"version": farmer.version if farmer else 1,
                                               "username": farmer.user.username if farmer and farmer.user_id else ""})
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        if action == "create":
            data = identity(data)
        try:
            accounts.staff_account(request.user, id, action, data, token(request))
            return redirect("/board/farmers/")
        except Problem as exc:
            return form_page(request, "Farmer " + action, form, exc.data["message"])
    action_labels = {
        "create": "Add farmer",
        "enable": "Enable portal access",
        "reset": "Reset farmer password",
        "suspend": "Suspend portal access",
        "reactivate": "Reactivate portal access",
    }
    return form_page(request, action_labels[action], form, back_url=f"/board/farmers/{id}/" if id else "/board/farmers/")


@require_GET
def registrations(request):
    require_role(request.user, "DO")
    apps = FarmerRegistration.objects.select_related("village", "reviewer").order_by("-pk")
    q = request.GET.get("q", "")[:255]
    if q:
        apps = apps.filter(Q(name__icontains=q) | Q(phone__icontains=q))
    if request.GET.get("state") in ("pending","review","approved","rejected"):
        apps = apps.filter(state=request.GET["state"])
    from django.utils.dateparse import parse_date
    for field, lookup in (("from","created_at__date__gte"),("to","created_at__date__lte")):
        value = request.GET.get(field)
        if value:
            try:
                parsed = parse_date(value)
            except ValueError:
                parsed = None
            if not parsed:
                raise Problem(400,"malformed","Choose a valid date.")
            apps=apps.filter(**{lookup:parsed})
    page = Paginator(apps, 25).get_page(request.GET.get("page"))
    for application in page:
        application.potential_match = accounts.matches(application).exists()
    return render(request, "farmer_registrations.html", {
        "page": page,
        "q": q,
        "state": request.GET.get("state", ""),
        "total": FarmerRegistration.objects.count(),
        "pending_count": FarmerRegistration.objects.filter(state="pending").count(),
        "review_count": FarmerRegistration.objects.filter(state="review").count(),
        "approved_count": FarmerRegistration.objects.filter(state="approved").count(),
    })


class EditFarmerForm(forms.Form):
    version = forms.IntegerField(widget=forms.HiddenInput)
    language = forms.ChoiceField(choices=[("en","English"),("hi","Hindi")])
    address = forms.CharField(max_length=255,required=False)


@require_http_methods(["GET","POST"])
def farmer_detail(request,id):
    require_role(request.user,"DO")
    farmer = get_object_or_404(Farmer.objects.select_related("user","village"),pk=id)
    form = EditFarmerForm(request.POST or None,initial={"version":farmer.version,
                                                        "language":farmer.language,"address":farmer.address})
    if request.method=="POST" and form.is_valid():
        data=form.cleaned_data
        from shared.commands import check_version
        def apply(actor,target):
            check_version(target,data["version"])
            target.language,target.address=data["language"],data["address"]
            target.version+=1
            target.save(update_fields=["language","address","version"])
            return target.pk,"updated"
        execute(actor_id=request.user.pk,roles="DO",token=token(request),action="staff_farmer_profile",
                subject=f"farmer:{id}",payload=data,scope=lambda _:Farmer.objects.filter(pk=id).first(),apply=apply)
        return redirect(f"/board/farmers/{id}/")
    return render(request,"farmer_detail.html",{
        "farmer":farmer,
        "form":form,
        "token":uuid4(),
        "plots":farmer.plot_set.select_related("village").order_by("label","pk"),
        "bookings":farmer.request_set.select_related("plot").order_by("-pk"),
    })


@require_GET
def issues(request):
    require_role(request.user, "DO")
    rows = FarmerIssue.objects.select_related("farmer","request").order_by("-pk")
    return render(request,"farmer_issues.html",{"rows":rows[:100]})


class ResolveForm(forms.Form):
    response = forms.CharField(max_length=255, widget=forms.Textarea)


@require_http_methods(["GET","POST"])
def resolve_issue(request,id):
    require_role(request.user,"DO")
    item = get_object_or_404(FarmerIssue,pk=id)
    form = ResolveForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        def apply(actor,target):
            if target.resolved:
                raise Problem(409,"already_closed","Issue already resolved.")
            target.response = form.cleaned_data["response"]
            target.resolved = timezone.now()
            target.save(update_fields=["response","resolved"])
            return target.pk,"resolved"
        execute(actor_id=request.user.pk,roles="DO",token=token(request),action="resolve_farmer_issue",
                subject=f"issue:{id}",payload=form.cleaned_data,
                scope=lambda _:FarmerIssue.objects.filter(pk=id).first(),apply=apply)
        return redirect("/board/farmer-issues/")
    return form_page(request,"Resolve farmer issue",form,error=item.detail)


class ReviewForm(forms.Form):
    version = forms.IntegerField(widget=forms.HiddenInput)
    action = forms.ChoiceField(choices=[("approve","Approve"),("review","Under review"),("reject","Reject")])
    farmer = forms.ModelChoiceField(Farmer.objects.none(), required=False,
                                    empty_label="Create new farmer")
    village = forms.ModelChoiceField(Village.objects.order_by("district","name"), required=False,
                                     label="Verified village (if applicant location was unavailable)")
    verified = forms.BooleanField(required=False, label="Identity verified and existing profile checked")
    reason = forms.CharField(required=False, max_length=255)


@require_http_methods(["GET","POST"])
def review(request, id):
    require_role(request.user, "DO")
    app = get_object_or_404(FarmerRegistration.objects.select_related("village", "reviewer", "farmer"), pk=id)
    form = ReviewForm(request.POST or None, initial={"version":app.version})
    form.fields["farmer"].queryset = accounts.matches(app)
    form.fields["farmer"].label_from_instance = lambda f: f"#{f.pk} {f.name} · {f.village.name} · {f.phone}"
    form.fields["village"].label_from_instance = lambda v: f"{v.name}, {v.district}"
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        data["farmer"] = data["farmer"].pk if data["farmer"] else None
        data["village"] = data["village"].pk if data["village"] else None
        try:
            accounts.review(request.user, id, data, token(request))
            return redirect("/board/farmer-registrations/")
        except Problem as exc:
            return form_page(request, "Review registration", form, exc.data["message"], app=app)
    return form_page(request, "Review registration", form, app=app)


class PasswordForm(forms.Form):
    current = forms.CharField(label="Current password",
                              widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
                              max_length=255, strip=False)
    password = forms.CharField(label="New password", widget=forms.PasswordInput(
        attrs={"autocomplete": "new-password"}), min_length=12, max_length=255, strip=False)
    confirmation = forms.CharField(label="Confirm new password", widget=forms.PasswordInput(
        attrs={"autocomplete": "new-password"}), min_length=12, max_length=255, strip=False)


def farmer_password_page(request, farmer, form, error=""):
    return render(request, "farmer_password.html", {
        "title": "Change password", "form": form, "error": error, "farmer": farmer,
        "office": business(), "token": request.POST.get("token", uuid4()),
    })


@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def password(request):
    farmer = portal_farmer(request.user)
    if not farmer:
        raise Problem(403, "forbidden", "Account unavailable.")
    form = PasswordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        def apply(actor, target):
            if not actor.check_password(data["current"]) or data["password"] != data["confirmation"]:
                raise Problem(422, "invalid_password", "Check current password and confirmation.")
            try:
                validate_password(data["password"], actor)
            except ValidationError as exc:
                raise Problem(422, "invalid_password", " ".join(exc.messages)) from None
            actor.set_password(data["password"])
            actor.save(update_fields=["password"])
            target.temporary_password = False
            target.save(update_fields=["temporary_password"])
            return target.pk, "changed"
        try:
            execute(actor_id=request.user.pk, roles={"Farmer"}, token=token(request),
                    action="farmer_password", subject=f"farmer:{farmer.pk}", payload={},
                    scope=portal_farmer, apply=apply)
            logout(request)
            return redirect("/login/?password_changed=1")
        except Problem as exc:
            return farmer_password_page(request, farmer, form, exc.data["message"])
    return farmer_password_page(request, farmer, form)


@require_GET
def home(request):
    farmer = portal_farmer(request.user)
    if not farmer:
        raise Problem(403, "forbidden", "Account unavailable.")
    if farmer.temporary_password:
        return redirect("/farmer/password/")
    from .farmer_portal import bookings_for, financial
    _, _, billed, paid = financial(farmer)
    rows = bookings_for(farmer)
    return render(request, "farmer_home.html", {
        "farmer":farmer, "office":business(), "due":billed-paid,
        "pending":rows.filter(state__in=["lead","queued"]).count(),
        "upcoming":rows.filter(state="reserved").order_by("desired").first(),
        "active":rows.filter(state__in=["running","out"]).first(),
    })
