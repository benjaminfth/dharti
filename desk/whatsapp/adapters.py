"""Adapt the service names from the team contract without importing any models."""
import os

from django.utils.module_loading import import_string

from .contracts import BusinessServiceContract, Profile, ReviewRequired, WriteResult


class DefaultDjangoBusinessAdapter:
    def __init__(self):
        from bookings import services as bookings
        from farmers import services as farmers
        from fleet import services as fleet

        self.farmers, self.fleet, self.bookings = farmers, fleet, bookings

    def find_farmer_by_phone(self, phone_number):
        key = self.farmers.find_farmer_by_phone(phone_number)
        if key is not None and (not isinstance(key, str) or not key.strip()):
            raise ReviewRequired
        return key

    def get_farmer_details(self, farmer_id):
        return Profile.model_validate(self.farmers.get_farmer_details(farmer_id))

    def get_equipment_choices(self):
        return self.fleet.get_equipment_choices()

    def register_farmer(self, data):
        return WriteResult.model_validate(self.farmers.register_farmer(data.model_dump()))

    def create_booking(self, data):
        return WriteResult.model_validate(self.bookings.create_booking(data.model_dump()))


def get_business_adapter() -> BusinessServiceContract:
    path = os.getenv("WHATSAPP_BUSINESS_ADAPTER")
    return import_string(path)() if path else import_string("desk.whatsapp.django_adapter.DjangoBusinessAdapter")()
