from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.contrib.auth.models import User
from django.utils import timezone

from desk.models import Notice
from field.tests import test_b20
from ledger.models import Commitment, Credit
from ledger.obligations import reminder_balance, reminder_rows


class ObligationTests(test_b20.CollectionsTests):
    def command(self, path, data, token=None):
        return self.client.post(path, data, content_type="application/json", headers={
            "Idempotency-Key": str(token or uuid4()),
            "X-CSRFToken": self.client.cookies["csrftoken"].value,
        })

    def test_due_reminder_dedup_and_payment(self):
        day = timezone.localdate()
        pk = self.charge.request_id
        path = f"/requests/{pk}/remind/"
        self.assertEqual(self.command(path, {}).status_code, 403)
        self.client.force_login(self.desk)
        self.client.get("/login/")
        credit = Credit.objects.create(request_id=pk, due=day + timedelta(days=1))
        self.assertFalse(reminder_rows(day))
        self.assertEqual(self.command(path, {}).status_code, 409)
        credit.due = day
        credit.save()
        token = uuid4()
        first = self.command(path, {}, token)
        self.assertEqual(first.status_code, 200, first.content)
        self.assertEqual(self.command(path, {}, token).json(), first.json())
        self.assertEqual(self.command(path, {}).json()["status"], "already_queued")
        self.assertEqual(Notice.objects.filter(kind="reminder", key=f"reminder:{pk}:{day}").count(), 1)
        self.assertTrue(reminder_rows(day)[0]["queued"])
        self.assertEqual(self.pay({"amount": "3000.00", "method": "cash"}).status_code, 200)
        self.assertFalse(reminder_rows(day))
        self.assertEqual(reminder_balance(pk, day), Decimal("0.00"))
        self.assertEqual(self.command(path, {}).status_code, 409)

    def test_owner_commitment_transitions(self):
        path = "/commitments/"
        data = {"machine": self.charge.machine_id, "kind": "subsidy",
                "basis": "2000000.00", "due": "2027-06-12", "ref": "CLAIM-1"}
        self.assertEqual(self.command(path, data).status_code, 403)
        self.client.force_login(User.objects.get(username="owner"))
        self.client.get("/login/")
        token = uuid4()
        first = self.command(path, data, token)
        self.assertEqual(first.status_code, 200, first.content)
        self.assertEqual(first.json(), self.command(path, data, token).json())
        self.assertEqual(self.command(path, data).status_code, 409)
        claim = Commitment.objects.get()
        self.assertEqual(claim.amount, Decimal("800000.00"))
        advance = f"{path}{claim.pk}/advance/"
        self.assertEqual(self.command(advance, {"state": "received"}).status_code, 409)
        self.assertEqual(self.command(advance, {"state": "submitted"}).status_code, 200)
        self.assertEqual(self.command(advance, {"state": "received"}).status_code, 200)
        emi = self.command(path, {**data, "kind": "emi", "basis": "15000.00", "ref": "EMI-1"}).json()["id"]
        self.assertEqual(Commitment.objects.get(pk=emi).amount, Decimal("15000.00"))
        self.assertEqual(self.command(f"{path}{emi}/advance/", {"state": "paid"}).status_code, 200)
