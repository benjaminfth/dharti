from django.urls import path

from . import fleet, fleet_views, maintenance, tools, views

urlpatterns = [
    path("bills/", views.history, name="bills"),
    path("fleet/overview/", fleet_views.overview, name="fleet-overview"),
    path("fleet/fuel/", fleet_views.fuel_logs, name="fleet-fuel"),
    path("fleet/inventory/", fleet_views.inventory, name="fleet-inventory"),
    path("fleet/inventory/create/", fleet_views.create_part_view, name="fleet-part-create"),
    path("fleet/inventory/<int:id>/", fleet_views.part_detail, name="fleet-part-detail"),
    path("fleet/machines/<int:id>/", fleet_views.machine_detail, name="fleet-machine-detail"),
    path("fleet/machines/<int:id>/meter/", fleet_views.adjust_meter_view, name="fleet-adjust-meter"),
    path("fleet/machines/<int:id>/service-config/", fleet_views.service_config_view, name="fleet-service-config"),
    path("fleet/machines/<int:id>/fuel/", fleet_views.staff_fuel_view, name="fleet-staff-fuel"),
    path("fleet/machines/<int:id>/maintenance/", fleet_views.schedule_maintenance_view, name="fleet-schedule-maintenance"),
    path("fleet/maintenance/<int:id>/action/", fleet_views.maintenance_action_view, name="fleet-maintenance-action"),
    path("fleet/machines/<int:id>/expense/", fleet_views.repair_expense_view, name="fleet-repair-expense"),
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
