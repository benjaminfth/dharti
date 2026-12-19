from django.urls import path

from .credit import terms_view
from .payroll import pay as wage_pay
from .owner_report import owner as owner_report, export as owner_export
from . import views, checkout_views

from .obligations import commitment, remind

urlpatterns = [
    path("requests/<int:id>/remind/", remind),
    path("commitments/", commitment),
    path("commitments/<int:id>/advance/", commitment),
    path("api/owner/", owner_report, {"api": True}),
    path("export/", owner_export),
    path("wages/<int:id>/pay/", wage_pay),
    path("requests/<int:id>/terms/", terms_view),
    path("charges/<int:id>/order/", checkout_views.order),
    path("attempts/<int:id>/verify/", checkout_views.verify),
    path("bills/", views.bills, name="bills"),
    path("api/bills/", views.bills, {"api": True}),
    path("farmers/<int:id>/bill/", views.statement, name="farmer-bill"),
    path("api/farmers/<int:id>/bill/", views.statement, {"api": True}),
    path("collections/", views.collections, name="collections"),
    path("api/collections/", views.collections, {"api": True}),
    path("charges/<int:id>/pay/", views.pay, name="charge-pay"),
]
