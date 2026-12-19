from django.db import models

from desk.models import Record
from field.models import Job


class Charge(Record):
    job = models.OneToOneField(Job, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=16, decimal_places=6)
    unit = models.CharField(max_length=8)
    rate = models.DecimalField(max_digits=16, decimal_places=2)
    amount = models.DecimalField(max_digits=24, decimal_places=2)
