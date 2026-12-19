from django.urls import path

from . import notices

urlpatterns = [
    path("messages/<int:notice_id>/send/", notices.send, name="notice-send"),
    path("messages/<int:notice_id>/refresh/", notices.refresh, name="notice-refresh"),
]
