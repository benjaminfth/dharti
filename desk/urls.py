from django.urls import include, path

from . import booking, completion_views, equipment_views, intake, views
from .commands import command


def route(pattern, handler, required, optional=""):
    return path(pattern, command, {"handler": handler, "action": handler.__name__,
                                   "required": required.split(), "optional": optional.split()})


urlpatterns = [
    path("", include("desk.settings_views")),
    path("jobs/<int:id>/submit-completion/", completion_views.submit, name="submit-completion"),
    path("completions/", completion_views.dashboard, name="completions"),
    path("completions/<int:id>/confirm/", completion_views.confirm, name="confirm-completion"),
    path("completions/<int:id>/retry-notice/", completion_views.retry_notice, name="retry-completion-notice"),
    path("completions/<int:id>/photo/", completion_views.proof, name="completion-photo"),
    path("equipment/", equipment_views.tracking, name="equipment-tracking"),
    path("equipment/dispatch/", equipment_views.dispatch, name="equipment-dispatch"),
    path("equipment/<int:id>/return/", equipment_views.receive, name="equipment-return"),
    path("equipment/<int:id>/status/", equipment_views.set_status, name="equipment-status"),
    path("desk/", views.dashboard),
    path("board/orders/<int:id>/", views.staff_order, name="staff-order"),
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
