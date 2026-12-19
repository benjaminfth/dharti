"""Compose application routes with the field service callbacks."""
from django.urls import include, path

from desk import booking
from field import views as field
from ledger.posting import post_work
from shared import flows
from .urls import handler400, handler403, handler404, handler500, urlpatterns as base

urlpatterns = [
    *base,
    path("api/work/", flows.work),
    path("", include("field.urls")),
    path("", include("ledger.urls")),
    path("requests/<int:id>/start/", field.start, {"begin": booking.begin}),
    path("jobs/<int:id>/finish/", field.finish,
         {"complete": booking.complete, "post_work": post_work}),
]
