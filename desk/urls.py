from django.urls import include, path

from . import booking, intake, views
from .commands import command


def route(pattern, handler, required, optional=""):
    return path(pattern, command, {"handler": handler, "action": handler.__name__,
                                   "required": required.split(), "optional": optional.split()})


urlpatterns = [
    path("", include("desk.settings_views")),
    path("desk/", views.dashboard),
    route("deals/", intake.deal, "name village service rate"),
    route("requests/<int:id>/hold/", booking.hold, "version hold reason"),
    route("leads/", intake.capture, "phone channel", "note"),
    route("farmers/", intake.farmer, "name phone village"),
    route("farmer-requests/", intake.add_request,
          "farmer service desired latest duration travel", "plot crop tool_type rate deal"),
    route("plots/", intake.plot, "farmer village label original unit"),
    route("requests/<int:id>/queue/", intake.queue,
          "version farmer service desired latest duration travel", "plot crop tool_type rate deal"),
    route("requests/<int:id>/reserve/", booking.reserve, "version start resources"),
    route("requests/<int:id>/cancel/", booking.cancel, "version reason"),
]
