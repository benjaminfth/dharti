from django.urls import path

from . import fleet, maintenance, views

urlpatterns = [
    path("machines/<int:id>/service/", maintenance.service_view),
    path("parts/<int:id>/move/", maintenance.move_view),
    path("api/fleet/", fleet.fleet_view, {"api": True}),
    path("machines/<int:id>/fault/", fleet.fault_view),
    path("faults/<int:id>/repair/", fleet.repair_view),
    path("jobs/<int:id>/fuel/", views.fuel, name="field_fuel"),
]
