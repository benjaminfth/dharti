from django.urls import path

from . import notices, screens

urlpatterns = [
    path("messages/", screens.messages, name="messages"),
    path("api/messages/", screens.read_messages, name="read-messages"),
    path("messages/<int:notice_id>/send/", notices.send, name="notice-send"),
    path("messages/<int:notice_id>/refresh/", notices.refresh, name="notice-refresh"),
]
