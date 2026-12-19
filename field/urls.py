from django.urls import path

from . import fleet, maintenance, tools, views

urlpatterns = [
    path("bills/", views.history, name="bills"),
    path("jobs/<int:id>/proof/", views.proof),
    path("jobs/<int:id>/quote/", views.quote, name="work_quote"),
    path("machines/<int:id>/service/", maintenance.service_view),
    path("parts/<int:id>/move/", maintenance.move_view),
    path("api/fleet/", fleet.fleet_view, {"api": True}),
    path("machines/<int:id>/fault/", fleet.fault_view),
    path("faults/<int:id>/repair/", fleet.repair_view),
    path("jobs/<int:id>/fuel/", views.fuel, name="field_fuel"),
    path("tools/", tools.tools, name="tools"),
    path("api/tools/", tools.tools, {"api": True}, name="tool_list"),
    path("requests/<int:id>/checkout/", tools.issue, name="checkout"),
    path("loans/<int:id>/return/", tools.receive, name="return_tool"),
]
