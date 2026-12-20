from datetime import timedelta
from uuid import uuid4

from desk.models import Plot, Request, Village
from .dispatch import DispatchCase


class IntakeTests(DispatchCase):
    def test_callback_and_conversion(self):
        self.client.force_login(self.staff)
        phone = "+910000009999"
        token = uuid4()
        data = {"phone": phone, "channel": "missed"}
        ack = self.post("/leads/", data, token).json()
        self.assertEqual(self.post("/leads/", data, token).json(), ack)
        self.assertEqual(self.client.get("/api/desk/", {"q": phone}).json()["items"][0]["id"], ack["id"])
        farmer = self.post("/farmers/", {"name": "Test", "phone": phone, "village": 1}).json()["id"]
        plot = {"farmer": farmer, "village": 2, "label": "North", "unit": "bigha", "original": "12"}
        self.assertEqual(self.post("/plots/", plot).json()["code"], "missing_factor")
        pk = self.post("/plots/", {**plot, "village": 1}).json()["id"]
        Village.objects.filter(pk=1).update(factor="0.50")
        self.assertEqual(Plot.objects.get(pk=pk).acres, 3)
        self.assertEqual(self.client.get("/api/desk/", {"q": phone}).json()["plots"][0]["id"], pk)
        payload = {"version": 1, "farmer": farmer, "plot": pk, "crop": "soybean", "service": "drill",
                   "desired": self.start.isoformat(), "latest": (self.start + timedelta(hours=4)).isoformat(),
                   "travel": 30, "duration": 120}
        for i in (ack["id"], self.post("/leads/", data).json()["id"]):
            path = f"/requests/{i}/queue/"
            self.assertEqual(self.post(path, {**payload, "plot": 1}).status_code, 404)
            self.assertEqual(self.post(path, payload).json()["status"], "queued")
            self.assertEqual(Request.objects.get(pk=i).rate, 900)

    def test_add_and_remove_farmer_requests(self):
        from django.utils import timezone
        from desk.queries import dashboard_context
        self.client.force_login(self.staff)
        ctx = dashboard_context(timezone.localdate(self.start))
        ram_requests = ctx["farmer_requests"][str(self.row.farmer_id)]
        self.assertGreaterEqual(len(ram_requests), 2)

        token = uuid4()
        payload = {
            "farmer": self.row.farmer_id, "plot": self.row.plot_id, "crop": "wheat",
            "service": "drill", "desired": self.start.isoformat(),
            "latest": (self.start + timedelta(hours=4)).isoformat(),
            "duration": 90, "travel": 30,
        }
        ack = self.post("/farmer-requests/", payload, token).json()
        self.assertEqual(ack["status"], "queued")
        self.assertEqual(self.post("/farmer-requests/", payload, token).json(), ack)
        self.assertEqual(self.post("/farmer-requests/", {**payload, "plot": 2}).status_code, 404)

        updated_ctx = dashboard_context(timezone.localdate(self.start))
        ids = [item["id"] for item in updated_ctx["farmer_requests"][str(self.row.farmer_id)]]
        self.assertIn(ack["id"], ids)
        self.assertIn(self.row.pk, ids)

        self.assertEqual(self.post(f"/requests/{ack['id']}/cancel/", {
            "version": 1, "reason": "Removed by dispatcher",
        }).status_code, 200)
        after_ctx = dashboard_context(timezone.localdate(self.start))
        after_ids = [item["id"] for item in after_ctx["farmer_requests"][str(self.row.farmer_id)]]
        self.assertNotIn(ack["id"], after_ids)
        self.assertIn(self.row.pk, after_ids)
