from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("desk", "0014_booking_order"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="request",
            constraint=models.CheckConstraint(
                condition=models.Q(("estimated_amount__isnull", True), ("estimated_amount__gte", 0), _connector="OR"),
                name="request_nonnegative_estimate",
            ),
        ),
    ]
