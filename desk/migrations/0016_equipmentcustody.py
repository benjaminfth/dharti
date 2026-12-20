from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.db.models.functions.datetime


class Migration(migrations.Migration):

    dependencies = [
        ("desk", "0015_merge_equipment_bundle_whatsapp"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="EquipmentCustody",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), editable=False)),
                ("status", models.CharField(default="dispatched", max_length=16)),
                ("dispatched_at", models.DateTimeField()),
                ("expected_return_at", models.DateTimeField()),
                ("returned_at", models.DateTimeField(blank=True, null=True)),
                ("dispatch_note", models.CharField(blank=True, max_length=255)),
                ("return_note", models.CharField(blank=True, max_length=255)),
                ("version", models.PositiveIntegerField(default=1)),
                ("dispatched_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
                ("operator", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("request", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="desk.request")),
                ("resource", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="desk.resource")),
                ("returned_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "indexes": [
                    models.Index(fields=["resource", "returned_at"], name="desk_equipm_resourc_507128_idx"),
                    models.Index(fields=["request", "resource"], name="desk_equipm_request_3e33df_idx"),
                ],
                "constraints": [
                    models.UniqueConstraint(
                        condition=models.Q(("returned_at__isnull", True)),
                        fields=("resource",),
                        name="one_open_equipment_custody",
                    ),
                    models.UniqueConstraint(
                        fields=("request", "resource"),
                        name="unique_request_resource_custody",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("status__in", ("dispatched", "in_use", "returned")), ("version__gt", 0)),
                        name="valid_custody_status",
                    ),
                    models.CheckConstraint(
                        condition=(
                            models.Q(("returned_at__isnull", False), ("returned_by__isnull", False), ("status", "returned"))
                            | models.Q(("returned_at__isnull", True), ("returned_by__isnull", True), ("status__in", ("dispatched", "in_use")))
                        ),
                        name="consistent_equipment_custody",
                    ),
                ],
            },
        ),
    ]
