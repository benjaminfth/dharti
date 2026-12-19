from uuid import uuid4
from field.tests.test_b20 import CollectionsTests
from ledger.credit import village_exposure
from ledger.models import Credit


class CreditTests(CollectionsTests):
    def test_terms_and_village_reconcile(self):
        self.client.force_login(self.desk)
        self.assertEqual(self.pay({"amount":"1500.00", "method":"cash"}).status_code, 200)
        path=f"/requests/{self.charge.request_id}/terms/"
        headers={"X-CSRFToken":self.client.cookies["csrftoken"].value,
                 "Idempotency-Key":str(uuid4())}
        data={"due":"2027-07-01", "note":"Mandi sale"}
        a=self.client.post(path,data,content_type="application/json",headers=headers)
        self.assertEqual(a.status_code,200)
        self.assertEqual(self.client.post(path,data,content_type="application/json",headers=headers).json(),a.json())
        self.assertEqual(Credit.objects.count(),1)
        self.assertEqual(village_exposure()[0]["due"],"1500.00")
        farmer=self.charge.request.farmer_id
        self.assertEqual(self.client.get(f"/api/farmers/{farmer}/bill/").json()["items"][0]["due"],"1500.00")
