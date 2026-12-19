from django.urls import path

from . import views

urlpatterns = [
    path("bills/", views.history, name="bills"),
    path("jobs/<int:id>/proof/", views.proof),
    path("jobs/<int:id>/quote/", views.quote, name="work_quote"),
    path("jobs/<int:id>/fuel/", views.fuel, name="field_fuel"),
]
