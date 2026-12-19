from django.urls import path

from desk.whatsapp.views import webhook

urlpatterns = [path("whatsapp/webhook/", webhook)]
