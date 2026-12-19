from django.urls import path

from . import views

urlpatterns = [
    path("bills/", views.bills, name="bills"),
    path("api/bills/", views.bills, {"api": True}),
    path("farmers/<int:id>/bill/", views.statement, name="farmer-bill"),
    path("api/farmers/<int:id>/bill/", views.statement, {"api": True}),
    path("collections/", views.collections, name="collections"),
    path("api/collections/", views.collections, {"api": True}),
    path("charges/<int:id>/pay/", views.pay, name="charge-pay"),
]
