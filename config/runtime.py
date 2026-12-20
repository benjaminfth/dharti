"""Compose application routes with the field service callbacks."""
from django.urls import include, path

from desk import booking
from field import views as field
from ledger.posting import post_work
from ledger.views import bills as farmer_bills
from shared.permissions import require_role
from shared import flows
from .urls import handler400, handler403, handler404, handler500, urlpatterns as base

def bills_workspace(request):
    if require_role(request.user, "FDO") == "F":
        return field.history(request)
    return farmer_bills(request)


urlpatterns = [
    path("bills/", bills_workspace),
    *base,
    path("", include("ledger.urls")),
    path("requests/<int:id>/start/", field.start, {"begin": booking.begin}),
    path("jobs/<int:id>/finish/", field.finish,
         {"complete": booking.complete, "post_work": post_work}),
]
