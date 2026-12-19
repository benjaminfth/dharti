from django.urls import path

from . import fleet, views

urlpatterns = [
    path("api/fleet/", fleet.fleet_view, {"api": True}),
    path("machines/<int:id>/fault/", fleet.fault_view),
    path("faults/<int:id>/repair/", fleet.repair_view),
    path("jobs/<int:id>/fuel/", views.fuel, name="field_fuel"),
]
