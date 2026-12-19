from django.urls import path

from . import booking
from .commands import command


def route(pattern, handler, required, optional=""):
    return path(pattern, command, {"handler": handler, "action": handler.__name__,
                                   "required": required.split(), "optional": optional.split()})


urlpatterns = [
    route("requests/<int:id>/reserve/", booking.reserve, "version start resources"),
    route("requests/<int:id>/cancel/", booking.cancel, "version reason"),
]
