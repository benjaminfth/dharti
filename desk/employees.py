import re
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, Q
from django.utils import timezone
from django.contrib.auth.models import Group, User
from django.contrib.sessions.models import Session
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from field.models import Job
from shared.commands import check_version
from shared.errors import Problem
from shared.permissions import STAFF_LANDINGS as LANDINGS
from .commands import invalid
from .models import Employee, Resource, Slot


def directory():
    return User.objects.filter(is_staff=False, is_superuser=False, groups__name__in=LANDINGS
                               ).distinct().select_related("employee", "resource").prefetch_related("groups")


def profile(user):
    # Accounts created before administration have no profile until their first edit.
    if hasattr(user, "employee"):
        return user.employee
    code = user.resource.code if hasattr(user, "resource") else f"STAFF-{user.pk}"
    return Employee(user=user, code=code, temporary=False)


def employees():
    for user in directory().order_by("username"):
        roles = [g.name for g in user.groups.all() if g.name in LANDINGS]
        if len(roles) != 1:
            continue
        info = profile(user)
        yield {"id": user.pk, "name": user.first_name or user.username, "username": user.username,
               "code": info.code, "role": roles[0], "phone": info.phone, "active": user.is_active,
               "version": info.version, "temporary": info.temporary}


def validate_details(data):
    if len(data["name"]) > 150 or data["role"] not in LANDINGS:
        invalid("role")
    if data["phone"] and not re.fullmatch(r"\+91[0-9]{10}", data["phone"]):
        raise Problem(422, "invalid_phone", "Enter +91 and ten digits.")


def set_password(user, password):
    if not 12 <= len(password) <= 255 or not password.strip():
        raise Problem(422, "weak_password", "Use a password of 12 to 255 characters.")
    try:
        validate_password(password, user)
    except ValidationError as exc:
        raise Problem(422, "weak_password", " ".join(exc.messages)) from None
    user.set_password(password)


def create_employee(actor, pk, data):
    validate_details(data)
    username = data["username"]
    code = data["code"].upper()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,149}", username):
        invalid("username")
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,31}", code) or code.startswith("STAFF-"):
        invalid("code")
    if (User.objects.filter(username__iexact=username).exists()
            or Employee.objects.filter(code__iexact=code).exists()
            or Resource.objects.filter(code__iexact=code).exists()):
        raise Problem(409, "duplicate_reference", "Username or employee code already in use.")
    user = User(username=username, first_name=data["name"])
    set_password(user, data["password"])
    setup_hash = user.password
    user.set_unusable_password()
    user.save()
    group, _ = Group.objects.get_or_create(name=data["role"])
    user.groups.add(group)
    Employee.objects.create(user=user, code=code, phone=data["phone"], setup_hash=setup_hash)
    if data["role"] == "F":
        Resource.objects.create(kind="operator", operator=user, code=code)
    return user.pk, "created"


def managed(actor, pk, data):
    user = directory().filter(pk=pk).first()
    if not user or len([g for g in user.groups.all() if g.name in LANDINGS]) != 1:
        raise Problem(404, "not_found", "Employee unavailable.")
    if user.pk == actor.pk:
        raise Problem(409, "protected_account", "Another owner must manage your account.")
    info = profile(user)
    check_version(info, data["version"])
    return user, info


def protect_work(unit):
    slots = Slot.objects.filter(resource=unit, released=None)
    if (slots.filter(Q(end__gt=timezone.now()) | Q(request__state__in=["running", "out"])).exists()
            or Job.objects.filter(state="running").filter(
                Q(machine__resource=unit) | Q(attachment=unit) | Q(operator__resource=unit)).exists()):
        raise Problem(409, "slot_taken", f"Finish current work on {unit.code}, move or cancel "
                      "its future bookings, or release its upcoming leave before deactivating.")


def edit_employee(actor, pk, data):
    user, info = managed(actor, pk, data)
    validate_details(data)
    role = data["role"]
    changed = not user.groups.filter(name=role).exists() or user.is_active != data["active"]
    if changed:
        if hasattr(user, "resource"):
            unit = user.resource
            enabled = role == "F" and data["active"]
            if not enabled and unit.active:
                protect_work(unit)
            unit.active = enabled
            unit.save(update_fields=["active"])
        elif role == "F":
            if Resource.objects.filter(code__iexact=info.code).exists():
                raise Problem(409, "duplicate_reference", "Resource code already in use.")
            Resource.objects.create(operator=user, code=info.code, kind="operator", active=data["active"])
        group, _ = Group.objects.get_or_create(name=role)
        user.groups.remove(*user.groups.filter(name__in=LANDINGS))
        user.groups.add(group)
        revoke(info)
    user.first_name = data["name"]
    user.is_active = data["active"]
    user.save(update_fields=["first_name", "is_active"])
    info.phone = data["phone"]
    info.version += 1
    info.save()
    return pk, "updated" if user.is_active else "disabled"


def revoke(info):
    # The small staff deployment uses Django's database session backend.
    sessions = Session.objects.filter(expire_date__gt=timezone.now())
    keys = [s.pk for s in sessions.iterator() if s.get_decoded().get("_auth_user_id") == str(info.user_id)]
    Session.objects.filter(pk__in=keys).delete()
    info.session_generation += 1


def reset_password(actor, pk, data):
    user, info = managed(actor, pk, data)
    if not user.is_active:
        raise Problem(409, "already_closed", "Activate the account before resetting its password.")
    set_password(user, data["password"])
    info.setup_hash = user.password
    info.temporary = True
    info.version += 1
    user.set_unusable_password()
    user.save(update_fields=["password"])
    revoke(info)
    info.save()
    return pk, "reset"


def delete_employee(actor, pk, data):
    user, info = managed(actor, pk, data)
    if hasattr(user, "resource"):
        protect_work(user.resource)
    try:
        with transaction.atomic():
            revoke(info)
            if hasattr(user, "resource"):
                user.resource.delete()
            if hasattr(user, "employee") and user.employee.pk:
                user.employee.delete()
            user.delete()
    except (ProtectedError, IntegrityError):
        raise Problem(
            409,
            "has_history",
            "This employee has linked historical records and cannot be permanently deleted. "
            "Disable their account instead to preserve audit history.",
        ) from None
    return pk, "deleted"
