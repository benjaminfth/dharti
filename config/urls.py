from django.urls import include, path

from desk.whatsapp.views import webhook
from shared import views

handler400 = "shared.errors.bad_request"
handler403 = "shared.errors.forbidden"
handler404 = "shared.errors.missing"
handler500 = "shared.errors.server_error"

urlpatterns = [
    path("", include("desk.whatsapp.urls")),
    path("whatsapp/webhook/", webhook, name="whatsapp-webhook"),
    path("login/", views.sign_in, name="login"),
    path("logout/", views.sign_out, name="logout"),
    path("health/", views.health, name="health"),
    path("board/", views.landing, {"roles": "DO", "title": "Dispatch board"}, name="board"),
    path("work/", views.landing, {"roles": "FDO", "title": "Work"}, name="work"),
    path("collections/", views.landing, {"roles": "FDO", "title": "Cash"}, name="collections"),
    path("fleet/", views.landing, {"roles": "MDO", "title": "Fleet"}, name="fleet"),
    path("owner/", views.landing, {"roles": "O", "title": "Overview"}, name="owner"),
]
