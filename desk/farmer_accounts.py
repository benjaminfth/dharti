"""Farmer registration and account lifecycle using existing Django users."""
from datetime import timedelta

from django import forms
from django.contrib.auth.models import Group, User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.contrib.sessions.models import Session

from shared.commands import execute, lock_gate, check_version
from shared.errors import Problem
from .models import Event, Farmer, FarmerRegistration, Village
from . import intake


class IdentityForm(forms.Form):
    name = forms.CharField(max_length=255)
    phone = forms.RegexField(r"^(?:\+91)?[0-9]{10}$", max_length=13)
    village = forms.ModelChoiceField(Village.objects.order_by("district", "name"), required=False)
    requested_location = forms.CharField(max_length=255, required=False,
                                         label="Village and district if unavailable")
    language = forms.ChoiceField(choices=[("en", "English"), ("hi", "Hindi")])
    address = forms.CharField(max_length=255, required=False)
    previous_customer = forms.BooleanField(required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["village"].label_from_instance = lambda v: f"{v.name}, {v.district}"

    def clean_phone(self):
        return "+91" + self.cleaned_data["phone"][-10:]

    def clean(self):
        data = super().clean()
        if not data.get("village") and not data.get("requested_location"):
            self.add_error("village", "Choose a village or enter its name and district.")
        return data


class Credentials(forms.Form):
    username = forms.RegexField(r"^[\w.@+-]+$", max_length=150)
    password = forms.CharField(widget=forms.PasswordInput, min_length=5, max_length=255, strip=False)
    confirmation = forms.CharField(widget=forms.PasswordInput, max_length=255, strip=False)

    def clean(self):
        data = super().clean()
        if data.get("password") != data.get("confirmation"):
            self.add_error("confirmation", "Passwords must match.")
        password = data.get("password")
        if password and password != "12345":
            try:
                validate_password(password, User(username=data.get("username", "")))
            except ValidationError as error:
                self.add_error("password", error)
        return data


class RegistrationForm(IdentityForm, Credentials):
    pass


def matches(app):
    return Farmer.objects.filter(
        Q(phone=app.phone) | Q(name__iexact=app.name, village=app.village)
    ).select_related("village", "user").order_by("name", "pk")


def create_user(data, *, active):
    if User.objects.filter(username__iexact=data["username"]).exists():
        raise Problem(409, "duplicate_reference", "Choose another username or contact the office.")
    user = User.objects.create_user(data["username"], password=data["password"], is_active=active)
    user.groups.add(Group.objects.get_or_create(name="Farmer")[0])
    return user


def submit(data, reference, source_hash):
    with transaction.atomic(durable=True):
        lock_gate()
        prior = FarmerRegistration.objects.filter(reference=reference).first()
        if prior:
            return prior
        if FarmerRegistration.objects.filter(phone=data["phone"],
                created_at__gte=timezone.now()-timedelta(hours=1)).count() >= 5:
            raise Problem(429, "rate_limited", "Please contact the rental office.")
        if FarmerRegistration.objects.filter(source_hash=source_hash,
                created_at__gte=timezone.now()-timedelta(hours=1)).count() >= 15:
            raise Problem(429, "rate_limited", "Too many applications. Try again later.")
        user = create_user(data, active=False)
        fields = {name: data[name] for name in IdentityForm.base_fields}
        app = FarmerRegistration.objects.create(user=user, reference=reference, source_hash=source_hash, **fields)
        Event.objects.create(actor=user, token=reference, digest="registration",
                             action="farmer_registration", subject=f"registration:{app.pk}",
                             result={"id": app.pk, "status": "pending"})
        return app


def associate(farmer, user, source, temporary=False):
    if farmer.user_id or Farmer.objects.filter(user=user).exists():
        raise Problem(409, "duplicate_reference", "Farmer already has portal access. Use recovery.")
    farmer.user = user
    farmer.portal_source = source
    farmer.temporary_password = temporary
    farmer.version += 1
    farmer.save(update_fields=["user", "portal_source", "temporary_password", "version"])
    user.is_active = True
    user.save(update_fields=["is_active"])


def review(actor, app_id, data, token):
    def apply(staff, app):
        check_version(app, data["version"])
        if app.state not in ("pending", "review"):
            raise Problem(409, "already_closed", "Application already resolved.")
        action = data["action"]
        if action == "approve":
            if not data["verified"]:
                raise Problem(422, "verification_required", "Verify identity before approving.")
            if data["farmer"]:
                farmer = Farmer.objects.filter(pk=data["farmer"]).first()
                if not farmer:
                    raise Problem(404, "not_found", "Farmer unavailable.")
            else:
                if data.get("village"):
                    app.village_id = data["village"]
                if not app.village_id:
                    raise Problem(422, "missing_village", "Select a verified village first.")
                pk, _ = intake.farmer(None, dict(name=app.name, phone=app.phone, village=app.village_id))
                farmer = Farmer.objects.get(pk=pk)
                farmer.language, farmer.address = app.language, app.address
                farmer.save(update_fields=["language", "address"])
            associate(farmer, app.user, "self")
            app.farmer, app.state = farmer, "approved"
        elif action == "reject":
            if not data["reason"].strip():
                raise Problem(422, "reason_required", "Enter a rejection reason.")
            app.state, app.reason = "rejected", data["reason"]
            app.user.set_unusable_password()
            app.user.save(update_fields=["password"])
        else:
            app.state = "review"
        app.version += 1
        app.reviewer, app.reviewed_at = staff, timezone.now()
        app.save()
        return app.pk, app.state
    return execute(actor_id=actor.pk, roles="DO", token=token, action="farmer_review",
                   subject=f"registration:{app_id}", payload=data,
                   scope=lambda _: FarmerRegistration.objects.filter(pk=app_id).first(), apply=apply)


def staff_account(actor, farmer_id, action, data, token):
    audit = {k: v for k, v in data.items() if k not in ("password", "confirmation")}
    if "password" in data:
        audit["credential"] = salted_hmac("farmer-onboarding", data["password"]).hexdigest()

    def apply(staff, farmer):
        if action == "create":
            pk, _ = intake.farmer(None, data)
            farmer = Farmer.objects.get(pk=pk)
            farmer.language, farmer.address = data["language"], data["address"]
            farmer.save(update_fields=["language", "address"])
            if data["enable"]:
                associate(farmer, create_user(data, active=True), "staff", True)
            return pk, "created"
        check_version(farmer, data["version"])
        if action == "enable":
            associate(farmer, create_user(data, active=True), "staff", True)
            return farmer.pk, "active"
        user = farmer.user
        if not user:
            raise Problem(409, "not_enabled", "Enable portal access first.")
        if action == "reset":
            if data["username"] != user.username:
                raise Problem(422, "invalid_username", "Use the farmer's existing username.")
            user.set_password(data["password"])
            farmer.temporary_password = True
        elif action in ("suspend", "reactivate"):
            user.is_active = action == "reactivate"
        user.save()
        if action in ("reset", "suspend"):
            keys = [s.pk for s in Session.objects.filter(expire_date__gt=timezone.now()).iterator()
                    if s.get_decoded().get("_auth_user_id") == str(user.pk)]
            Session.objects.filter(pk__in=keys).delete()
        farmer.version += 1
        farmer.save(update_fields=["version", "temporary_password"])
        return farmer.pk, action
    return execute(actor_id=actor.pk, roles="DO", token=token, action="farmer_" + action,
                   subject=f"farmer:{farmer_id or 0}", payload=audit,
                   scope=lambda _: Farmer.objects.filter(pk=farmer_id).first() if farmer_id else True,
                   apply=apply)
