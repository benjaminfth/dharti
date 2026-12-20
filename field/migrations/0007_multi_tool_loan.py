from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("desk", "0014_booking_order"),
        ("field", "0006_merge_reserved_machines"),
    ]

    operations = [
        migrations.AlterField(
            model_name="loan",
            name="request",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="desk.request"),
        ),
    ]
