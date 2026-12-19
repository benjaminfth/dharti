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
