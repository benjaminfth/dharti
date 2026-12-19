from django.urls import path

from . import tools, views

urlpatterns = [
    path("jobs/<int:id>/fuel/", views.fuel, name="field_fuel"),
    path("tools/", tools.tools, name="tools"),
    path("api/tools/", tools.tools, {"api": True}, name="tool_list"),
    path("requests/<int:id>/checkout/", tools.issue, name="checkout"),
    path("loans/<int:id>/return/", tools.receive, name="return_tool"),
]
