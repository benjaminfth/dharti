from uuid import uuid4
from urllib.parse import urlencode

from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings

from desk.models import Event, Farmer, FarmerIssue, FarmerRegistration, Village
from desk.models import Plot, Request, Slot
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch
from decimal import Decimal
import json
from desk.models import Resource
from field.models import Job, Machine
from ledger.models import Charge, Receipt, Attempt
from ledger.checkout import Capture


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class FarmerPortalTests(TestCase):
    def setUp(self):
        self.village = Village.objects.create(name="Test village", district="Test district", factor=1)
        self.dispatcher = User.objects.create_user("dispatch", password="synthetic")
        self.dispatcher.groups.add(Group.objects.create(name="D"))
        self.details = dict(name="Test farmer", phone="9123456789", village=self.village.pk,
                            username="farmer-test", password="12345", confirmation="12345",
                            language="en", address="", requested_location="")

    def register(self):
        self.client.get("/farmer/register/")
        data = {**self.details, "token":self.client.session["registration_token"]}
        self.assertRedirects(self.client.post("/farmer/register/", data), "/farmer/registration/submitted/")
        return FarmerRegistration.objects.get()

    def login_response(self, username, password):
        return self.client.post("/login/", urlencode(dict(username=username, password=password)),
                                content_type="application/x-www-form-urlencoded")

    def test_pwa_public_resources_and_session_entry(self):
        self.assertRedirects(self.client.get("/farmer/"), "/login/")
        manifest = self.client.get("/farmer/manifest.webmanifest").json()
        self.assertEqual(manifest["scope"], "/farmer/")
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual({icon["sizes"] for icon in manifest["icons"]}, {"192x192", "512x512"})
        worker = self.client.get("/farmer/sw.js")
        self.assertEqual(worker["Service-Worker-Allowed"], "/farmer/")
        self.assertContains(worker, "request.method !== 'GET'")
        self.assertContains(self.client.get("/farmer/offline/"), "Connect to continue")

    def test_pending_and_rejected_registration_feedback(self):
        app = self.register()
        self.assertContains(self.login_response(app.user.username, "wrong"), "Sign-in failed")
        self.assertContains(self.login_response(app.user.username, self.details["password"]),
                            "awaiting office approval")
        self.assertNotIn("_auth_user_id", self.client.session)
        reviewer = self.client_class()
        reviewer.force_login(self.dispatcher)
        reviewer.post(f"/board/farmer-registrations/{app.pk}/", dict(action="reject",
                      reason="Unverified", version=1, token=uuid4()))
        self.assertContains(self.client.get("/farmer/registration/submitted/"), "registration was declined")
        self.assertContains(self.login_response(app.user.username, self.details["password"]), "Sign-in failed")

    def test_assisted_login_preserves_exact_password(self):
        secret = " Assigned-credential-47 "
        self.client.force_login(self.dispatcher)
        self.assertRedirects(self.client.post("/board/farmers/create/", {
            **self.details, "password":secret, "confirmation":secret, "enable":"on", "token":uuid4()
        }), "/board/farmers/")
        farmer = Farmer.objects.get()
        self.client.logout()
        self.assertRedirects(self.login_response(farmer.user.username, secret), "/farmer/",
                             fetch_redirect_response=False)
        self.assertRedirects(self.client.get("/farmer/"), "/farmer/password/")

    def test_enable_suspend_reactivate_and_missing_profile(self):
        farmer = Farmer.objects.create(name="Existing", phone="+919123456789", village=self.village)
        self.client.force_login(self.dispatcher)
        self.assertRedirects(self.client.post(f"/board/farmers/{farmer.pk}/enable/", {
            "username":"enabled", "password":"12345", "confirmation":"12345",
            "version":farmer.version, "verified":"on", "token":uuid4()
        }), "/board/farmers/")
        for action in ("suspend", "reactivate"):
            farmer.refresh_from_db()
            self.client.force_login(self.dispatcher)
            self.assertRedirects(self.client.post(f"/board/farmers/{farmer.pk}/{action}/", {
                "version":farmer.version, "verified":"on", "token":uuid4()
            }), "/board/farmers/")
            self.client.logout()
            response = self.login_response("enabled", "12345")
            if action == "suspend":
                self.assertContains(response, "portal access is inactive")
                self.assertNotIn("_auth_user_id", self.client.session)
            else:
                self.assertRedirects(response, "/farmer/", fetch_redirect_response=False)
                self.assertEqual(self.client.session["_auth_user_id"], str(farmer.user_id))
        self.client.post("/logout/")
        farmer.user = None
        farmer.save(update_fields=["user"])
        self.assertContains(self.login_response("enabled", "12345"), "profile needs to be linked")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_existing_profile_registration_and_scope(self):
        existing = Farmer.objects.create(name="Test farmer", phone="+919123456789", village=self.village)
        app = self.register()
        self.assertFalse(app.user.is_active)
        self.assertEqual(Farmer.objects.count(), 1)
        self.client.force_login(self.dispatcher)
        key = uuid4()
        data = dict(action="approve", farmer=existing.pk, verified="on", reason="", version=1, token=key)
        for _ in range(2):
            self.assertRedirects(self.client.post(f"/board/farmer-registrations/{app.pk}/", data),
                                 "/board/farmer-registrations/")
        existing.refresh_from_db()
        self.assertEqual(existing.user_id, app.user_id)
        self.assertEqual(Farmer.objects.count(), 1)
        self.client.logout()
        self.assertRedirects(self.client.post("/login/", urlencode({"username":self.details["username"],
            "password":self.details["password"]}), content_type="application/x-www-form-urlencoded"), "/farmer/")
        self.assertEqual(self.client.get("/board/").status_code, 403)
        self.assertEqual(self.client.get("/board/farmers/").status_code, 403)
        self.assertContains(self.client.get("/farmer/"), "Test farmer")

    def test_reject_and_staff_enable(self):
        app = self.register()
        self.client.force_login(self.dispatcher)
        self.assertRedirects(self.client.post(f"/board/farmer-registrations/{app.pk}/",
            dict(action="reject", reason="Unverified", version=1, token=uuid4())), "/board/farmer-registrations/")
        app.refresh_from_db()
        self.assertEqual(app.state, "rejected")
        self.assertFalse(app.user.is_active)
        data = {**self.details, "username":"another-farmer", "enable":"on", "token":uuid4()}
        self.assertRedirects(self.client.post("/board/farmers/create/", data), "/board/farmers/")
        farmer = Farmer.objects.get()
        self.assertTrue(farmer.temporary_password)
        self.assertTrue(farmer.user.check_password("12345"))
        self.client.force_login(farmer.user)
        self.assertRedirects(self.client.get("/farmer/"), "/farmer/password/")
        self.client.force_login(self.dispatcher)
        self.assertRedirects(self.client.post(f"/board/farmers/{farmer.pk}/suspend/",
            dict(version=farmer.version, verified="on", token=uuid4())), "/board/farmers/")
        farmer.user.refresh_from_db()
        self.assertFalse(farmer.user.is_active)

    def test_hindi_tool_history_is_scoped_to_farmer(self):
        response = self.client.get("/login/?lang=hi")
        self.assertContains(response, "<h1>लॉगिन</h1>", html=True)
        self.assertContains(self.client.get("/farmer/register/"), "उपयोगकर्ता नाम")
        user = User.objects.create_user("tool-history")
        user.groups.add(Group.objects.create(name="Farmer"))
        farmer = Farmer.objects.create(name="Customer", phone="+919123456789",
                                       village=self.village, user=user, language="hi")
        other = Farmer.objects.create(name="Other", phone=farmer.phone, village=self.village)
        for owner, tool in [(farmer, "SPR"), (other, "PMP")]:
            Request.objects.create(farmer=owner, phone=owner.phone, channel="portal",
                                   tool_type=tool, service="tool")
        self.client.force_login(user)
        page = self.client.get("/farmer/tools/")
        self.assertContains(page, "छिड़काव यंत्र")
        self.assertNotContains(page, "पानी का पंप")

    def test_farmer_booking_scope_and_replay(self):
        user = User.objects.create_user("portal", password="synthetic")
        user.groups.add(Group.objects.get_or_create(name="Farmer")[0])
        farmer = Farmer.objects.create(name="Portal", phone="+919123456789", village=self.village, user=user)
        self.client.force_login(user)
        data = dict(label="Field", village=self.village.pk, original="2", unit="acre", token=uuid4())
        for _ in range(2):
            self.assertRedirects(self.client.post("/farmer/plots/new/", data), "/farmer/plots/")
        plot = Plot.objects.get(farmer=farmer)
        start = timezone.now()+timedelta(days=1)
        data = dict(service="rotavator", plot=plot.pk, crop="wheat", desired=start.isoformat(),
                    latest=(start+timedelta(hours=5)).isoformat(), duration=120, token=uuid4())
        for _ in range(2):
            self.assertEqual(self.client.post("/farmer/bookings/new/", data).status_code, 302)
        row = Request.objects.get()
        self.assertEqual((row.channel,row.state,row.farmer_id),("portal","lead",farmer.pk))
        self.assertContains(self.client.get(f"/farmer/bookings/{row.pk}/"), "Rotavator")
        other = User.objects.create_user("other", password="synthetic")
        other.groups.add(Group.objects.get(name="Farmer"))
        Farmer.objects.create(name="Other", phone=farmer.phone, village=self.village, user=other)
        self.client.force_login(other)
        self.assertEqual(self.client.get(f"/farmer/bookings/{row.pk}/").status_code,404)
        self.assertEqual(self.client.post("/farmer/bookings/new/", {**data,"token":uuid4()}).status_code,200)
        self.assertEqual(Request.objects.count(),1)

    def test_erp_booking_register_detail_and_versioned_update(self):
        user = User.objects.create_user("erp-farmer", password="synthetic")
        user.groups.add(Group.objects.get_or_create(name="Farmer")[0])
        farmer = Farmer.objects.create(name="Portal", phone="+919123456789", village=self.village, user=user)
        plot = Plot.objects.create(farmer=farmer, village=self.village, label="North field",
                                   original=2, unit="acre", factor=1, acres=2)
        start = timezone.now() + timedelta(days=2)
        row = Request.objects.create(farmer=farmer, phone=farmer.phone, channel="portal", plot=plot,
                    crop="wheat", service="rotavator", desired=start,
                    latest=start+timedelta(hours=5), duration=120, travel=0, note="Initial note",
                    requested_quantity=Decimal("2.00"), estimated_amount=Decimal("2000.00"))
        self.client.force_login(user)
        listing = self.client.get("/farmer/bookings/")
        self.assertContains(listing, f"href=\"/farmer/bookings/{row.pk}/\"")
        self.assertContains(listing, "Requested window")
        self.assertContains(listing, "Farmer portal")

        # 1. Read-only view mode: no listing filters, no visible Version, structured header & disabled fieldset
        detail = self.client.get(f"/farmer/bookings/{row.pk}/")
        self.assertContains(detail, f"#{row.pk}")
        self.assertContains(detail, "Tractor + Rotavator")
        self.assertContains(detail, 'id="edit-booking-btn"')
        self.assertContains(detail, 'id="save-booking-btn"')
        self.assertContains(detail, 'id="discard-booking-btn"')
        self.assertContains(detail, '<fieldset id="booking-fieldset" class="bd-fieldset" disabled>')
        self.assertContains(detail, 'data-editing="false"')
        self.assertNotContains(detail, 'id="booking-state"')
        self.assertNotContains(detail, "<dt>Version</dt>")

        # 2. Validation error on inline POST stays in edit mode and preserves entered values
        invalid_form = dict(
            service="rotavator", plot=plot.pk, crop="mustard", tool_type="",
            requested_quantity="3.00",
            desired=(start + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
            latest=(start - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"),
            duration=180, note="Preserved draft note", version=row.version, token=uuid4(),
        )
        bad_resp = self.client.post(f"/farmer/bookings/{row.pk}/", invalid_form)
        self.assertEqual(bad_resp.status_code, 200)
        self.assertContains(bad_resp, 'data-editing="true"')
        self.assertContains(bad_resp, "Preserved draft note")
        self.assertContains(bad_resp, "mustard")
        self.assertContains(bad_resp, "Choose an end after the start.")

        # 3. Valid inline POST updates booking & recalculates estimate
        valid_form = {**invalid_form, "latest": (start + timedelta(days=1, hours=5)).strftime("%Y-%m-%dT%H:%M"), "token": uuid4()}
        response = self.client.post(f"/farmer/bookings/{row.pk}/", valid_form)
        self.assertRedirects(response, f"/farmer/bookings/{row.pk}/")
        row.refresh_from_db()
        self.assertEqual((row.duration, row.crop, row.note, row.version), (180, "mustard", "Preserved draft note", 2))
        self.assertEqual(row.estimated_amount, Decimal("3000.00"))

        # 4. Stale version rejected cleanly
        stale = self.client.post(f"/farmer/bookings/{row.pk}/", {**valid_form, "version": 1, "token": uuid4()})
        self.assertEqual(stale.status_code, 200)
        self.assertContains(stale, "Refresh the record.")

        # 5. Legacy /update/ endpoint remains compatible
        edit = self.client.get(f"/farmer/bookings/{row.pk}/update/")
        self.assertEqual(edit.status_code, 200)
        self.assertContains(edit, 'data-editing="true"')

        # 6. Non-editable state hides Edit button and rejects POST with 409
        row.rate = Decimal("1000.00")
        row.state = "reserved"
        row.save(update_fields=["rate", "state"])
        ro_detail = self.client.get(f"/farmer/bookings/{row.pk}/")
        self.assertNotContains(ro_detail, 'id="edit-booking-btn"')
        self.assertEqual(self.client.post(f"/farmer/bookings/{row.pk}/", {**valid_form, "version": row.version, "token": uuid4()}).status_code, 409)

        # 7. Hindi localization on Booking Details + Download invoice link when completed & billed
        Charge.objects.create(request=row, village=self.village, quantity=Decimal("3"), rate=Decimal("1000.00"), amount=Decimal("3000.00"))
        row.state = "done"
        row.save(update_fields=["state"])
        done_detail = self.client.get(f"/farmer/bookings/{row.pk}/")
        self.assertContains(done_detail, "Download invoice")
        self.assertContains(done_detail, "/pdf/")
        farmer.language = "hi"
        farmer.save(update_fields=["language"])
        hi_detail = self.client.get(f"/farmer/bookings/{row.pk}/")
        self.assertContains(hi_detail, "मेरी बुकिंग")
        self.assertContains(hi_detail, "ट्रैक्टर और रोटावेटर")
        self.assertContains(hi_detail, "बिल डाउनलोड करें")

        self.assertEqual(self.client.get("/farmer/plots/").status_code, 200)
        self.assertContains(self.client.get(f"/farmer/plots/{plot.pk}/"), "North field")

    def make_cancellable_booking(self, username="cancel-farmer", state="queued"):
        user = User.objects.create_user(username, password="synthetic")
        user.groups.add(Group.objects.get_or_create(name="Farmer")[0])
        farmer = Farmer.objects.create(name=username, phone="+919123456789", village=self.village, user=user)
        plot = Plot.objects.create(farmer=farmer, village=self.village, label="North field",
                                   original=2, unit="acre", factor=1, acres=2)
        desired = timezone.now() + timedelta(days=2)
        row = Request.objects.create(
            farmer=farmer, phone=farmer.phone, channel="portal", plot=plot, crop="wheat",
            service="rotavator", desired=desired, latest=desired + timedelta(hours=5),
            duration=120, travel=0, rate=Decimal("1200.00"), state=state,
        )
        return user, farmer, row

    def test_farmer_cancels_owned_unassigned_booking_once_and_keeps_history(self):
        user, farmer, row = self.make_cancellable_booking()
        self.client.force_login(user)
        token = uuid4()
        post = {"version": row.version, "token": token, "reason": "Rain forecast"}
        for _ in range(2):
            self.assertRedirects(self.client.post(f"/farmer/bookings/{row.pk}/cancel/", post),
                                 f"/farmer/bookings/{row.pk}/")
        row.refresh_from_db()
        self.assertEqual((row.state, row.version, row.cancellation_source, row.cancelled_by_id,
                          row.cancellation_reason),
                         ("cancelled", 2, "farmer", user.pk, "Rain forecast"))
        self.assertIsNotNone(row.cancelled_at)
        self.assertEqual(Event.objects.filter(actor=user, action="farmer_booking_cancel").count(), 1)
        self.assertContains(self.client.get("/farmer/bookings/"), "Cancelled")
        self.assertContains(self.client.get(f"/farmer/bookings/{row.pk}/"), "Rain forecast")
        from desk.queries import inbox, queue
        self.assertEqual(list(queue().values_list("pk", flat=True)), [])
        entry = inbox({"state": "cancelled"}, 1, "-id")["items"][0]
        self.assertEqual(entry["cancellation_source"], "farmer")
        self.assertEqual(entry["cancelled_by"], user.username)
        self.assertEqual(entry["cancellation_reason"], "Rain forecast")
        self.client.force_login(self.dispatcher)
        attempted = self.client.post(f"/requests/{row.pk}/reserve/", json.dumps({
            "version": row.version, "start": row.desired.isoformat(), "resources": [1],
        }), content_type="application/json", HTTP_IDEMPOTENCY_KEY=str(uuid4()))
        self.assertEqual(attempted.status_code, 409)
        self.assertEqual(attempted.json()["code"], "already_closed")

    def test_farmer_cancel_requires_auth_ownership_and_post(self):
        user, farmer, row = self.make_cancellable_booking()
        self.client.force_login(user)
        self.assertEqual(self.client.get(f"/farmer/bookings/{row.pk}/cancel/").status_code, 405)
        self.client.logout()
        self.assertEqual(self.client.post(f"/farmer/bookings/{row.pk}/cancel/", {
            "version": row.version, "token": uuid4()
        }).status_code, 401)
        other, _, _ = self.make_cancellable_booking("other-cancel-farmer")
        self.client.force_login(other)
        self.assertEqual(self.client.post(f"/farmer/bookings/{row.pk}/cancel/", {
            "version": row.version, "token": uuid4()
        }).status_code, 404)
        row.refresh_from_db()
        self.assertEqual(row.state, "queued")

    def test_farmer_cancel_rejects_assignment_job_and_financial_commitments(self):
        user, farmer, row = self.make_cancellable_booking("blocked-cancel-farmer")
        resource = Resource.objects.create(code="T-CANCEL", kind="tractor")
        self.client.force_login(user)
        data = {"version": row.version, "token": uuid4()}
        Slot.objects.create(resource=resource, request=row, start=row.desired,
                            end=row.latest, reason="booking")
        self.assertRedirects(self.client.post(f"/farmer/bookings/{row.pk}/cancel/", data),
                             f"/farmer/bookings/{row.pk}/")
        row.refresh_from_db()
        self.assertEqual(row.state, "queued")
        Slot.objects.filter(request=row).update(released=timezone.now())
        machine = Machine.objects.create(resource=resource)
        operator = User.objects.create_user("cancel-operator")
        job = Job.objects.create(request=row, operator=operator, machine=machine,
                                 start=timezone.now(), initial=100)
        data["token"] = uuid4()
        self.client.post(f"/farmer/bookings/{row.pk}/cancel/", data)
        row.refresh_from_db()
        self.assertEqual(row.state, "queued")
        job.delete()
        charge = Charge.objects.create(request=row, machine=machine, village=self.village,
                                       quantity=1, rate=100, amount=100)
        data["token"] = uuid4()
        self.client.post(f"/farmer/bookings/{row.pk}/cancel/", data)
        row.refresh_from_db()
        self.assertEqual(row.state, "queued")
        self.assertTrue(Charge.objects.filter(pk=charge.pk).exists())

    def test_farmer_cancel_rejects_financial_credit_and_non_upcoming_statuses(self):
        user, farmer, row = self.make_cancellable_booking("credit-cancel-farmer")
        from ledger.models import Credit
        Credit.objects.create(request=row, due=timezone.localdate() + timedelta(days=1))
        self.client.force_login(user)
        self.client.post(f"/farmer/bookings/{row.pk}/cancel/", {
            "version": row.version, "token": uuid4()
        })
        row.refresh_from_db()
        self.assertEqual(row.state, "queued")
        for state in ("reserved", "running", "out", "done", "cancelled"):
            _, _, candidate = self.make_cancellable_booking(f"status-{state}", state=state)
            farmer_user = candidate.farmer.user
            self.client.force_login(farmer_user)
            self.client.post(f"/farmer/bookings/{candidate.pk}/cancel/", {
                "version": candidate.version, "token": uuid4()
            })
            candidate.refresh_from_db()
            self.assertEqual(candidate.state, state)

    @patch("desk.farmer_payments.RazorpayTest")
    def test_payment_ownership_partial_capture_and_replay(self, provider):
        user = User.objects.create_user("pay-farmer", password="synthetic")
        user.groups.add(Group.objects.get_or_create(name="Farmer")[0])
        farmer = Farmer.objects.create(name="Pay",phone="+919123456789",village=self.village,user=user)
        row = Request.objects.create(farmer=farmer,phone=farmer.phone,channel="portal")
        operator = User.objects.create_user("op")
        machine = Machine.objects.create(resource=Resource.objects.create(code="T01",kind="tractor"))
        job = Job.objects.create(request=row,operator=operator,machine=machine,start=timezone.now(),initial=100)
        charge = Charge.objects.create(job=job,request=row,machine=machine,village=self.village,
                                       quantity=3,rate=1000,amount=3000)
        self.client.force_login(user)
        provider.return_value.create_order.return_value = "order_mock"
        provider.return_value.verify.return_value = Capture("order_mock","pay_mock",Decimal("1500"))
        self.assertContains(self.client.get("/farmer/bills/"),"3,000.00")
        self.assertContains(self.client.post(f"/farmer/bills/{charge.pk}/pay/",{"amount":"3001","token":uuid4()}),
                            "exceeds outstanding")
        self.assertFalse(Attempt.objects.exists())
        data = {"amount":"1500","token":uuid4()}
        for _ in range(2):
            self.assertEqual(self.client.post(f"/farmer/bills/{charge.pk}/pay/",data).status_code,302)
        provider.return_value.create_order.assert_called_once()
        attempt = Attempt.objects.get()
        url = f"/farmer/payments/{attempt.pk}/"
        verify = {"razorpay_order_id":"order_mock","razorpay_payment_id":"pay_mock",
                  "razorpay_signature":"synthetic","token":uuid4()}
        for _ in range(2):
            self.assertRedirects(self.client.post(url,verify),"/farmer/bills/")
        self.assertEqual(Receipt.objects.count(),1)
        self.assertEqual(Receipt.objects.get().amount,Decimal("1500"))
        other = User.objects.create_user("unrelated")
        other.groups.add(Group.objects.get(name="Farmer"))
        Farmer.objects.create(name="Other",phone=farmer.phone,village=self.village,user=other)
        self.client.force_login(other)
        self.assertEqual(self.client.get(url).status_code,404)
        self.assertEqual(self.client.get(f"/farmer/bills/{charge.pk}/pay/").status_code,404)

    def test_erp_billing_invoices_receipts_statement_and_private_pdfs(self):
        from ledger.models import Credit
        from django.contrib.auth.models import Group
        user = User.objects.create_user("billing-owner")
        user.groups.add(Group.objects.get_or_create(name="Farmer")[0])
        farmer = Farmer.objects.create(name="Billing farmer", phone="9123456789",
                                       village=self.village, user=user)
        request = Request.objects.create(farmer=farmer, phone=farmer.phone, channel="portal",
                                         service="rotavator")
        charge = Charge.objects.create(request=request, village=self.village, quantity=Decimal("2.50"),
                                       rate=Decimal("1000.00"), amount=Decimal("2500.00"), unit="acre")
        first = Receipt.objects.create(charge=charge, actor=user, method="cash", amount=Decimal("500.00"))
        Receipt.objects.create(charge=charge, actor=user, method="upi", amount=Decimal("1000.00"),
                               reference="txn-billing-2")
        Credit.objects.create(request=request, due=timezone.localdate() - timedelta(days=1))

        self.client.force_login(user)
        listing = self.client.get("/farmer/bills/")
        self.assertContains(listing, "BILL-%06d" % charge.pk)
        self.assertContains(listing, "₹2,500.00")
        self.assertContains(listing, "₹1,500.00")
        self.assertContains(listing, "Overdue")
        self.assertContains(listing, "REC-%06d" % first.pk)
        self.assertContains(self.client.get("/farmer/bills/", {"status": "Overdue"}),
                            "BILL-%06d" % charge.pk)
        paid_filter = self.client.get("/farmer/bills/", {"status": "Paid", "from": "", "to": ""})
        self.assertEqual(paid_filter.context["invoices"].paginator.count, 0)
        self.assertEqual(self.client.get("/farmer/bills/", {
            "from": timezone.localdate().isoformat(), "to": timezone.localdate().isoformat()
        }).context["invoices"].paginator.count, 1)
        self.assertEqual(self.client.get(f"/farmer/bills/{charge.pk}/").status_code, 200)
        self.assertContains(self.client.get(f"/farmer/bills/{charge.pk}/"), "Payment history")
        self.assertEqual(self.client.get(f"/farmer/receipts/{first.pk}/").status_code, 200)
        self.assertContains(self.client.get(f"/farmer/receipts/{first.pk}/"), "REC-%06d" % first.pk)
        statement = self.client.get("/farmer/statement/")
        self.assertContains(statement, "Opening balance")
        self.assertContains(statement, "Closing outstanding")
        self.assertContains(statement, "₹1,000.00")

        for url in (f"/farmer/bills/{charge.pk}/pdf/", f"/farmer/receipts/{first.pk}/pdf/",
                    "/farmer/statement/pdf/"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "application/pdf")
            self.assertTrue(response.content.startswith(b"%PDF-"))

        outsider = User.objects.create_user("billing-outsider")
        outsider.groups.add(Group.objects.get(name="Farmer"))
        other_farmer = Farmer.objects.create(name="Another", phone="9123456780",
                                             village=self.village, user=outsider)
        self.client.force_login(outsider)
        for url in (f"/farmer/bills/{charge.pk}/", f"/farmer/bills/{charge.pk}/pdf/",
                    f"/farmer/receipts/{first.pk}/", f"/farmer/receipts/{first.pk}/pdf/"):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertNotContains(self.client.get("/farmer/statement/"), farmer.name)
        self.assertFalse(Charge.objects.filter(request__farmer=other_farmer).exists())

    def test_farmer_profile_edit_language_metrics_password_and_support_scope(self):
        user = User.objects.create_user("profile-farmer", password="synthetic")
        user.groups.add(Group.objects.get_or_create(name="Farmer")[0])
        farmer = Farmer.objects.create(name="Profile Farmer", phone="9123456789",
                                       village=self.village, user=user, address="Old address")
        plot = Plot.objects.create(farmer=farmer, village=self.village, label="Home field",
                                   original=Decimal("2"), unit="acre", factor=Decimal("1"),
                                   acres=Decimal("2"))
        row = Request.objects.create(farmer=farmer, phone=farmer.phone, channel="portal",
                                     plot=plot, service="rotavator", state="lead", rate=100,
                                     duration=60, travel=0)
        charge = Charge.objects.create(request=row, village=self.village, quantity=1, rate=100,
                                       amount=100, unit="acre")
        receipt = Receipt.objects.create(charge=charge, actor=user, method="cash", amount=25)
        issue = FarmerIssue.objects.create(farmer=farmer, request=row, kind="billing",
                                           detail="Please explain the remaining balance")
        self.client.force_login(user)

        profile = self.client.get("/farmer/profile/")
        self.assertContains(profile, "FAR-%06d" % farmer.pk)
        self.assertContains(profile, "₹75.00")
        self.assertContains(profile, "TKT-%06d" % issue.pk)
        self.assertContains(profile, "Pending staff review")

        self.assertEqual(self.client.post("/farmer/profile/", {
            "action": "save_profile", "version": farmer.version, "name": "Asha Farmer",
            "address": "New address", "phone": "0000000000", "village": "999",
            "token": uuid4(),
        }).status_code, 400)
        self.assertEqual(self.client.post("/farmer/profile/", {
            "action": "save_profile", "version": farmer.version, "name": "Asha Farmer",
            "address": "New address", "token": uuid4(),
        }).status_code, 302)
        farmer.refresh_from_db()
        self.assertEqual((farmer.name, farmer.address, farmer.phone, farmer.village_id, farmer.version),
                         ("Asha Farmer", "New address", "9123456789", self.village.pk, 2))
        self.assertEqual(Event.objects.filter(actor=user, action="farmer_profile_update").count(), 1)

        self.assertEqual(self.client.post("/farmer/profile/", {
            "action": "save_language", "version": farmer.version, "language": "hi",
            "token": uuid4(),
        }).status_code, 302)
        farmer.refresh_from_db()
        self.assertEqual(farmer.language, "hi")
        self.assertContains(self.client.get("/farmer/profile/"), "प्रोफ़ाइल")

        detail = self.client.get(f"/farmer/issues/{issue.pk}/")
        self.assertContains(detail, "Please explain the remaining balance")
        self.assertContains(detail, f"/farmer/bookings/{row.pk}/")
        self.assertContains(detail, "कार्यालय की समीक्षा लंबित")
        self.assertEqual(self.client.get(f"/farmer/receipts/{receipt.pk}/").status_code, 200)
        outsider = User.objects.create_user("profile-outsider")
        outsider.groups.add(Group.objects.get(name="Farmer"))
        Farmer.objects.create(name="Outsider", phone="9123456780", village=self.village, user=outsider)
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(f"/farmer/issues/{issue.pk}/").status_code, 404)

        self.client.force_login(user)
        password_page = self.client.get("/farmer/password/")
        self.assertContains(password_page, "Show passwords")
        changed = self.client.post("/farmer/password/", {
            "current": "synthetic", "password": "A-new-unique-passphrase-74!",
            "confirmation": "A-new-unique-passphrase-74!", "token": uuid4(),
        })
        self.assertRedirects(changed, "/login/?password_changed=1", fetch_redirect_response=False)
        self.assertContains(self.client.get("/login/?password_changed=1"), "password was changed")
        self.assertTrue(user.__class__.objects.get(pk=user.pk).check_password("A-new-unique-passphrase-74!"))
