import re
from django.contrib.auth.models import Group, User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from shared.errors import Problem
from shared.permissions import LANDINGS
from .commands import invalid
from .models import Employee, Resource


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
    user.save()
    group, _ = Group.objects.get_or_create(name=data["role"])
    user.groups.add(group)
    Employee.objects.create(user=user, code=code, phone=data["phone"])
    if data["role"] == "F":
        Resource.objects.create(kind="operator", operator=user, code=code)
    return user.pk, "created"
