from decimal import Decimal

from django import forms
from django.utils import timezone
from django.utils.timezone import now as counter_time

from desk.booking import transition
from desk.bundles import unavailable
from desk.models import Request, Slot
from shared.commands import execute
from shared.errors import Problem

from .forms import FieldForm
from .models import Loan, Machine
from .queries import occupied_tools

DEPOSIT = Decimal("1000.00")


class ConditionForm(FieldForm):
    error_message = "Check the tool details."
    condition = forms.CharField(max_length=255)

    def validated(self):
        if (not isinstance(self.data, dict) or self.data.keys() != self.fields.keys()
                or any(not isinstance(v, str) for v in self.data.values())):
            raise Problem(400, "malformed", "Check the tool details.")
        try:
            self.data["condition"].encode()
        except UnicodeError:
            raise Problem(400, "malformed", "Invalid condition.") from None
        return super().validated()


class CheckoutForm(ConditionForm):
    due = forms.DateField(input_formats=["%Y-%m-%d"])
    deposit = forms.DecimalField(decimal_places=2, min_value=DEPOSIT, max_value=DEPOSIT)

    def clean_due(self):
        due = self.cleaned_data["due"]
        if due.isoformat() != self.data["due"]:
            raise forms.ValidationError("Use YYYY-MM-DD.")
        return due


class ReturnForm(ConditionForm):
    damage = forms.DecimalField(decimal_places=2, min_value=Decimal("0"), max_value=DEPOSIT)


def checkout(*, actor_id, request_id, token, payload):
    values = CheckoutForm(payload).validated()

    def scope(actor):
        return Request.objects.filter(pk=request_id, service="tool").first()

    def apply(actor, booking):
        if booking.state not in ("reserved", "out"):
            raise Problem(409, "already_closed", "This tool is no longer reserved.")
        now = counter_time()
        today = timezone.localdate(now)
        slots = list(Slot.objects.filter(request=booking, released=None).select_related("resource").order_by("pk"))
        expected = int(booking.requested_quantity or 1)
        if len(slots) != expected:
            raise Problem(409, "slot_taken", "Expected one reserved tool per requested unit.")
        issued_ids = set(Loan.objects.filter(request=booking).values_list("machine__resource_id", flat=True))
        slot = next((entry for entry in slots if entry.resource_id not in issued_ids), None)
        if slot is None:
            raise Problem(409, "already_closed", "All reserved tools have been issued.")
        tool = slot.resource
        if (tool.kind != "tool" or not tool.active or not tool.code.startswith(booking.tool_type)
                or not slot.start <= now < slot.end):
            raise Problem(409, "slot_taken", "Check the tool tag and reservation window.")
        if not today < values["due"] <= timezone.localdate(slot.end):
            raise Problem(422, "invalid_due", "Choose a later date within the reservation.")
        machine, _ = Machine.objects.get_or_create(resource=tool)
        if (Machine.objects.filter(resource=tool, down=True).exists()
                or Slot.objects.filter(resource=tool, released=None,
                                       request__state__in=["out", "running"]).exclude(request=booking).exists()
                or occupied_tools([tool.pk])):
            raise Problem(409, "slot_taken", "Tool unavailable. Check open loans.")
        if booking.state == "reserved":
            transition(booking, "out")
        loan = Loan.objects.create(request=booking, machine=machine, issued=today,
                                   due=values["due"], out_condition=values["condition"],
                                   deposit=values["deposit"])
        return loan.pk, "out"

    return execute(actor_id=actor_id, roles="DO", token=token, action="checkout",
                   subject=f"request:{request_id}", payload=payload, scope=scope, apply=apply)


def return_tool(*, actor_id, loan_id, token, payload):
    values = ReturnForm(payload).validated()

    def scope(actor):
        return Loan.objects.select_related("request").filter(
            pk=loan_id, request__service="tool",
        ).first()

    def apply(actor, loan):
        if loan.returned or loan.request.state != "out":
            raise Problem(409, "already_closed", "This loan is no longer open.")
        loan.returned = timezone.localdate(counter_time())
        if loan.returned < loan.issued:
            raise Problem(409, "invalid_date", "Check the issue date.")
        loan.in_condition = values["condition"]
        loan.damage = values["damage"]
        loan.refund = loan.deposit - loan.damage
        loan.save(update_fields=["returned", "in_condition", "damage", "refund"])
        loans = Loan.objects.filter(request=loan.request)
        expected = int(loan.request.requested_quantity or 1)
        if loans.count() == expected and not loans.filter(returned=None).exists():
            Slot.objects.filter(request=loan.request, released=None).update(released=counter_time())
            transition(loan.request, "done")
            from ledger.posting import post_tool
            post_tool(loan)
        return loan.pk, "returned"

    return execute(actor_id=actor_id, roles="DO", token=token, action="return",
                   subject=f"loan:{loan_id}", payload=payload, scope=scope, apply=apply)
