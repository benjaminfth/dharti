from django.db import models


class WhatsAppEvent(models.Model):
    account = models.CharField(max_length=32)
    message_id = models.CharField(max_length=512)
    kind = models.CharField(max_length=64)
    payload = models.JSONField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = (("account", "message_id", "kind"),)
