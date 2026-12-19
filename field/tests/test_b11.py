from decimal import Decimal
from uuid import uuid4

from desk.tests.dispatch import DispatchCase
from field.maintenance import move_part
from field.models import Machine, Movement, Part, Service


class MaintenanceTests(DispatchCase):
    def test_threshold_and_service(self):
        self.client.force_login(self.owner)
        machine = Machine.objects.create(resource_id=1, meter=580, due=500, interval=100)
        self.assertEqual(self.client.get("/fleet/").context["dashboard"]["fleet"]["items"][0]["overdue"], "80")
        path = f"/machines/{machine.pk}/service/"
        self.assertEqual(self.post(path, {"reading": "579", "cost": "100.00"}).status_code, 422)
        key = uuid4()
        data = {"reading": "580", "cost": "100.00"}
        response = self.post(path, data, key)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.post(path, data, key).json(), response.json())
        machine.refresh_from_db()
        self.assertEqual(machine.due, Decimal("680"))
        self.assertEqual(Service.objects.count(), 1)

    def test_last_spare(self):
        part = Part.objects.create(sku="BELT", label="Belt", minimum=2)
        move_part(actor_id=self.owner.pk, part_id=part.pk, token=uuid4(),
                  payload={"delta": 1, "reason": "Received"})
        def take(index):
            return move_part(actor_id=self.owner.pk, part_id=part.pk, token=uuid4(),
                             payload={"delta": -1, "reason": "Issued"})["status"]

        self.assertCountEqual(self.race(take), ["recorded", "insufficient_stock"])
        self.assertEqual(sum(Movement.objects.values_list("delta", flat=True)), 0)
        self.client.force_login(self.owner)
        stock = self.client.get("/fleet/").context["dashboard"]["fleet"]["parts"][0]
        self.assertLess(stock["balance"], stock["minimum"])
