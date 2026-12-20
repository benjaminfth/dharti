from django.urls import path
from . import farmer_views as views
from . import farmer_portal as portal
from . import farmer_payments as payments
from . import farmer_pwa as pwa

urlpatterns = [
    path("farmer/manifest.webmanifest", pwa.manifest),
    path("farmer/sw.js", pwa.worker),
    path("farmer/offline/", pwa.offline),
    path("farmer/", views.home),
    path("farmer/register/", views.register),
    path("farmer/registration/submitted/", views.submitted),
    path("farmer/password/", views.password),
    path("farmer/equipment/", portal.equipment),
    path("farmer/plots/", portal.plots),
    path("farmer/plots/new/", portal.add_plot),
    path("farmer/plots/<int:id>/edit/", portal.edit_plot),
    path("farmer/bookings/", portal.bookings),
    path("farmer/bookings/new/", portal.new_booking),
    path("farmer/bookings/batch/", portal.batch_booking),
    path("farmer/bookings/<int:id>/", portal.bookings),
    path("farmer/jobs/", portal.jobs),
    path("farmer/tools/", portal.tools),
    path("farmer/jobs/<int:id>/photo/", portal.proof),
    path("farmer/bills/", portal.bills),
    path("farmer/payments/", portal.bills),
    path("farmer/bills/<int:id>/pay/", payments.pay),
    path("farmer/payments/<int:id>/", payments.checkout),
    path("farmer/profile/", portal.profile),
    path("farmer/help/", portal.help_page),
    path("farmer/issues/new/", portal.issue),
    path("farmer/bookings/<int:id>/issue/", portal.issue),
    path("board/farmer-issues/", views.issues),
    path("board/farmer-issues/<int:id>/", views.resolve_issue),
    path("board/farmers/", views.directory),
    path("board/farmers/create/", views.manage, {"action":"create"}),
    path("board/farmers/<int:id>/", views.farmer_detail),
    path("board/farmers/<int:id>/<str:action>/", views.manage),
    path("board/farmer-registrations/", views.registrations),
    path("board/farmer-registrations/<int:id>/", views.review),
]
