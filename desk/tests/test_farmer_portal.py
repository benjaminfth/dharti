from uuid import uuid4
from urllib.parse import urlencode

from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings

from desk.models import Farmer, FarmerRegistration, Village
from desk.models import Plot, Request
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch
from decimal import Decimal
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
        self.assertRedirects(self.client.get("/farmer/equipment/"), "/farmer/bookings/batch/")
        self.assertContains(self.client.get("/farmer/bookings/batch/?service=rotavator&service=tool"), "batch-form")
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

    def test_batch_booking_is_atomic_and_replay_safe(self):
        user = User.objects.create_user("batch")
        user.groups.add(Group.objects.get_or_create(name="Farmer")[0])
        farmer = Farmer.objects.create(name="Batch", phone="+919123456789", village=self.village, user=user)
        plot = Plot.objects.create(farmer=farmer, village=self.village, label="Field",
                                   original=Decimal("2"), unit="acre", factor=Decimal("1"), acres=Decimal("2"))
        self.client.force_login(user)
        start = timezone.now() + timedelta(days=2)
        data = {"token": str(uuid4()), "service": ["rotavator", "tool"]}
        for key, extras in (("rotavator", {"plot": plot.pk, "crop": "Wheat"}),
                            ("tool", {"tool_type": "SPR"})):
            data.update({f"{key}-service": key, f"{key}-desired": start.strftime("%Y-%m-%d %H:%M"),
                         f"{key}-latest": (start + timedelta(days=1)).strftime("%Y-%m-%d %H:%M"),
                         f"{key}-duration": 120})
            data.update({f"{key}-{field}": value for field, value in extras.items()})
        self.assertEqual(self.client.post("/farmer/bookings/batch/", data).status_code, 302)
        rows = list(Request.objects.filter(farmer=farmer).order_by("pk"))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].booking_reference, rows[1].booking_reference)
        self.client.post("/farmer/bookings/batch/", data)
        self.assertEqual(Request.objects.filter(farmer=farmer).count(), 2)
        bad = {**data, "token": str(uuid4()), "tool-latest": start.strftime("%Y-%m-%d %H:%M")}
        self.assertEqual(self.client.post("/farmer/bookings/batch/", bad).status_code, 200)
        self.assertEqual(Request.objects.filter(farmer=farmer).count(), 2)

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
        self.assertContains(self.client.get("/farmer/bills/"),"3000")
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
