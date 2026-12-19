from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Now


class Record(models.Model):
    created_at = models.DateTimeField(db_default=Now(), editable=False)

    class Meta:
        abstract = True


class Gate(Record):
    label = models.CharField(max_length=255, unique=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(id=1), name="single_gate")]


class Event(Record):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    token = models.UUIDField()
    digest = models.CharField(max_length=255)
    action = models.CharField(max_length=255)
    subject = models.CharField(max_length=255, db_index=True)
    result = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["actor", "token"], name="actor_replay_token")
        ]
