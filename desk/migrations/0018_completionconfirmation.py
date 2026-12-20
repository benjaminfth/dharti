from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.db.models.functions.datetime


class Migration(migrations.Migration):

    dependencies = [
        ("desk", "0017_merge_cancellation_equipment_custody"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="request",
            name="request_state",
        ),
        migrations.AddConstraint(
            model_name="request",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("channel__in", ("call", "missed", "voice", "group", "portal")),
                    (
                        "state__in",
                        (
                            "lead",
                            "queued",
                            "reserved",
                            "held",
                            "running",
                            "pending_confirmation",
                            "out",
                            "done",
                            "cancelled",
                        ),
                    ),
                    ("version__gt", 0),
                ),
                name="request_state",
            ),
        ),
        migrations.CreateModel(
            name="CompletionConfirmation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), editable=False)),
                ("job_id", models.PositiveIntegerField(unique=True)),
                ("image_ref", models.CharField(max_length=255)),
                ("final_meter", models.DecimalField(decimal_places=6, max_digits=16)),
                ("idle_hours", models.DecimalField(decimal_places=6, default=0, max_digits=16)),
                ("acres", models.DecimalField(decimal_places=6, max_digits=16)),
                ("submitted_at", models.DateTimeField()),
                ("status", models.CharField(default="pending_confirmation", max_length=24)),
                ("confirmed_role", models.CharField(blank=True, max_length=16)),
                ("confirmed_at", models.DateTimeField(blank=True, null=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("confirmed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
                ("notice", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="desk.notice")),
                ("request", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, to="desk.request")),
                ("submitted_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "indexes": [
                    models.Index(fields=["status", "submitted_at"], name="desk_comple_status_bde2bd_idx"),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("status__in", ("pending_confirmation", "confirmed")), ("version__gt", 0)),
                        name="valid_completion_status",
                    ),
                    models.CheckConstraint(
                        condition=(
                            models.Q(
                                ("confirmed_at__isnull", False),
                                ("confirmed_by__isnull", False),
                                ("status", "confirmed"),
                            )
                            & ~models.Q(("confirmed_role", ""))
                        )
                        | models.Q(
                            ("confirmed_at__isnull", True),
                            ("confirmed_by__isnull", True),
                            ("confirmed_role", ""),
                            ("status", "pending_confirmation"),
                        ),
                        name="consistent_completion_confirmation",
                    ),
                ],
            },
        ),
    ]
