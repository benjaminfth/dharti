"""Authenticated test checkout using the existing ledger and provider boundary."""
import os
from uuid import uuid4
from decimal import Decimal

from django import forms
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from ledger.checkout import RazorpayTest, paise
from ledger.checkout_posting import ensure_collectible, post_capture
from ledger.models import Attempt, Receipt
from shared.commands import execute
from shared.errors import Problem
from .farmer_portal import charges_for
from .farmer_views import farmer_required, token


class AmountForm(forms.Form):
    amount = forms.DecimalField(min_value=Decimal("1.00"), max_digits=16, decimal_places=2)


def attempt_scope(actor, pk):
    return Attempt.objects.filter(pk=pk, actor=actor,
        charge__job__request__farmer__user=actor,
        charge__job__request__farmer__temporary_password=False).select_related("charge").first()


@require_http_methods(["GET","POST"])
def pay(request,id):
    farmer = farmer_required(request)
    charge = get_object_or_404(charges_for(farmer),pk=id)
    paid = Receipt.objects.filter(charge=charge).aggregate(total=Sum("amount",default=0))["total"]
    due = charge.amount-paid
    form = AmountForm(request.POST or None,initial={"amount":due})
    error = ""
    if request.method == "POST" and form.is_valid():
        amount = form.cleaned_data["amount"]
        claimed = []
        try:
            provider = RazorpayTest()
            paise(amount)
            def apply(actor,target):
                ensure_collectible(target)
                paid = Receipt.objects.filter(charge=target).aggregate(total=Sum("amount",default=0))["total"]
                if amount > target.amount-paid:
                    raise Problem(422,"invalid_amount","Payment exceeds outstanding amount.")
                attempt = Attempt.objects.create(charge=target,actor=actor,amount=amount)
                claimed.append(attempt.pk)
                return attempt.pk,attempt.state
            ack = execute(actor_id=request.user.pk,roles={"Farmer"},token=token(request),
                          action="portal_checkout",subject=f"charge:{id}",payload={"amount":str(amount)},
                          scope=lambda actor:charges_for(farmer).filter(pk=id,
                              job__request__farmer__user=actor,
                              job__request__farmer__temporary_password=False).first(),apply=apply)
            if claimed:
                try:
                    order = provider.create_order(attempt_id=ack["id"],amount=amount)
                    state = "ready"
                except Problem:
                    order,state = None,"review"
                def record(actor,attempt):
                    if attempt.state != "creating":
                        raise Problem(409,"payment_review","Checkout requires review.")
                    attempt.order_id,attempt.state = order,state
                    attempt.save(update_fields=["order_id","state"])
                    return attempt.pk,state
                execute(actor_id=request.user.pk,roles={"Farmer"},token=uuid4(),
                        action="portal_checkout_order",subject=f"attempt:{ack['id']}",
                        payload={"state":state,"order":order},
                        scope=lambda actor:attempt_scope(actor,ack["id"]),apply=record)
            return redirect(f"/farmer/payments/{ack['id']}/")
        except Problem as exc:
            error = exc.data["message"]
    return render(request,"farmer_payment.html",{"charge":charge,"due":due,"form":form,
                  "token":request.POST.get("token",uuid4()),"error":error})


@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def checkout(request,id):
    farmer_required(request)
    attempt = attempt_scope(request.user,id)
    if not attempt:
        raise Problem(404,"not_found","Payment unavailable.")
    error = ""
    if request.method == "POST":
        if attempt.state not in ("ready","posted"):
            raise Problem(409,"payment_review","Contact dispatch to reconcile this attempt.")
        data = {k:request.POST.get(k,"") for k in
                ("razorpay_order_id","razorpay_payment_id","razorpay_signature")}
        try:
            capture = RazorpayTest().verify(order_id=attempt.order_id,amount=attempt.amount,payload=data)
            post_capture(actor_id=request.user.pk,attempt_id=id,token=token(request),capture=capture)
            return redirect("/farmer/bills/")
        except Problem as exc:
            error = exc.data["message"]
    key = os.getenv("RAZORPAY_KEY_ID","")
    return render(request,"farmer_payment.html",{"attempt":attempt,"key":key if key.startswith("rzp_test_") else "",
                  "paise":int(attempt.amount*100),"token":uuid4(),"error":error})
