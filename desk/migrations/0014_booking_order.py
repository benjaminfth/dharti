import django.db.models.deletion
import django.db.models.functions.datetime
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("desk", "0013_farmer_cancellation_metadata"),
    ]

    operations = [
        migrations.CreateModel(
            name="BookingOrder",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), editable=False)),
                ("phone", models.CharField(max_length=255)),
                ("note", models.TextField(default="")),
                ("farmer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="desk.farmer")),
            ],
            options={"abstract": False},
        ),
        migrations.AddField(
            model_name="request",
            name="order",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="desk.bookingorder"),
        ),
        migrations.AddField(
            model_name="request",
            name="requested_quantity",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=16, null=True),
        ),
        migrations.AddField(
            model_name="request",
            name="estimated_amount",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=16, null=True),
        ),
        migrations.AddConstraint(
            model_name="request",
            constraint=models.CheckConstraint(
                condition=models.Q(("requested_quantity__isnull", True), ("requested_quantity__gt", 0), _connector="OR"),
                name="request_positive_quantity",
            ),
        ),
    ]
