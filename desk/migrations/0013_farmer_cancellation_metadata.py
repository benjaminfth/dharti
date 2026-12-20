from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("desk", "0012_merge_equipment_farmer"),
    ]

    operations = [
        migrations.AddField(
            model_name="request",
            name="cancelled_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="request",
            name="cancelled_by",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name="farmer_cancellations", to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="request",
            name="cancellation_source",
            field=models.CharField(blank=True, max_length=16),
        ),
        migrations.AddField(
            model_name="request",
            name="cancellation_reason",
            field=models.CharField(blank=True, max_length=255),
        ),
    ]
