from django.urls import include, path

from desk.whatsapp.views import webhook
from desk import chat
from desk import views as desk
from field.fleet import fleet_view
from ledger.owner_report import owner as owner_report
from shared import flows, views

handler400 = "shared.errors.bad_request"
handler403 = "shared.errors.forbidden"
handler404 = "shared.errors.missing"
handler500 = "shared.errors.server_error"

urlpatterns = [
    path("", include("desk.farmer_urls")),
    path("inbox/", chat.inbox),
    path("inbox/<int:id>/audio/", chat.audio),
    path("inbox/<int:id>/reply/", chat.reply),
    path("", include("field.urls")),
    path("api/work/", views.work_data, name="work-data"),
    path("", include("desk.whatsapp.urls")),
    path("whatsapp/webhook/", webhook, name="whatsapp-webhook"),
    path("", include("desk.urls")),
    path("login/", views.sign_in, name="login"),
    path("logout/", views.sign_out, name="logout"),
    path("health/", views.health, name="health"),
    path("board/", desk.dashboard, name="board"),
    path("api/board/", desk.schedule, name="schedule"),
    path("api/desk/", desk.inbox, name="inbox"),
    path("work/", views.landing, {"roles": "FDO", "title": "Work"}, name="work"),
    path("fleet/", fleet_view, name="fleet"),
    path("owner/", desk.dashboard, {"owner": True}, name="owner"),
    path("owner/finances/", owner_report, name="owner-finances"),
    path("owner/dispatch/", desk.dashboard, {"owner": True}, name="owner-dispatch"),
]
