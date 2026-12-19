from django.urls import path

from . import views

urlpatterns = [
    path("jobs/<int:id>/quote/", views.quote, name="field_quote"),
    path("jobs/<int:id>/fuel/", views.fuel, name="field_fuel"),
]
