from decimal import Decimal
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.db.models.functions.datetime


class Migration(migrations.Migration):

    dependencies = [
        ("field", "0006_merge_reserved_machines"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="machine",
            name="approaching_threshold",
            field=models.DecimalField(decimal_places=6, default=Decimal("10"), max_digits=16),
        ),
        migrations.AddField(
            model_name="machine",
            name="last_meter_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="machine",
            name="last_service_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="machine",
            name="last_service_meter",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=16, null=True),
        ),
        migrations.AlterField(
            model_name="fill",
            name="job",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="field.job"),
        ),
        migrations.AddField(
            model_name="fill",
            name="fueled_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="fill",
            name="meter_reading",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=16, null=True),
        ),
        migrations.AddField(
            model_name="fill",
            name="note",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="fill",
            name="recorded_by",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name="fill",
            name="unit_price",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=16, null=True),
        ),
        migrations.AddField(
            model_name="part",
            name="active",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="part",
            name="category",
            field=models.CharField(blank=True, default="", max_length=64),
        ),
        migrations.AddField(
            model_name="part",
            name="compatible_types",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="part",
            name="description",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="part",
            name="unit",
            field=models.CharField(default="unit", max_length=24),
        ),
        migrations.AddField(
            model_name="part",
            name="unit_cost",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=16),
        ),
        migrations.AddField(
            model_name="movement",
            name="fault",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="field.fault"),
        ),
        migrations.AddField(
            model_name="movement",
            name="kind",
            field=models.CharField(default="adjustment", max_length=16),
        ),
        migrations.AddField(
            model_name="movement",
            name="recorded_by",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name="movement",
            name="unit_cost",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=16),
        ),
        migrations.AlterField(
            model_name="movement",
            name="service",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="field.service"),
        ),
        migrations.CreateModel(
            name="MeterLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), editable=False)),
                ("source", models.CharField(default="job", max_length=16)),
                ("previous_reading", models.DecimalField(decimal_places=6, max_digits=16)),
                ("new_reading", models.DecimalField(decimal_places=6, max_digits=16)),
                ("delta", models.DecimalField(decimal_places=6, max_digits=16)),
                ("reason", models.CharField(blank=True, default="", max_length=255)),
                ("actor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("job", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="field.job")),
                ("machine", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="field.machine")),
                ("service", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="field.service")),
            ],
            options={
                "indexes": [models.Index(fields=["machine", "created_at"], name="field_meter_machine_753f70_idx")],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("new_reading__gte", 0), ("previous_reading__gte", 0)),
                        name="valid_meter_log_readings",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="MaintenanceOrder",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), editable=False)),
                ("title", models.CharField(max_length=150)),
                ("description", models.CharField(blank=True, default="", max_length=255)),
                ("scheduled_start", models.DateTimeField()),
                ("scheduled_end", models.DateTimeField()),
                ("status", models.CharField(default="scheduled", max_length=16)),
                ("completion_meter", models.DecimalField(blank=True, decimal_places=6, max_digits=16, null=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("assigned_to", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
                ("machine", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="field.machine")),
                ("service", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="field.service")),
            ],
            options={
                "indexes": [models.Index(fields=["machine", "status", "scheduled_start"], name="field_maint_machine_508670_idx")],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("scheduled_end__gt", models.F("scheduled_start")))
                        & models.Q(("status__in", ("scheduled", "in_progress", "completed", "cancelled")), ("version__gt", 0)),
                        name="valid_maintenance_order",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="MaintenanceAlert",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), editable=False)),
                ("kind", models.CharField(max_length=16)),
                ("severity", models.CharField(default="warning", max_length=16)),
                ("title", models.CharField(max_length=150)),
                ("detail", models.CharField(blank=True, default="", max_length=255)),
                ("current_meter", models.DecimalField(blank=True, decimal_places=6, max_digits=16, null=True)),
                ("threshold_meter", models.DecimalField(blank=True, decimal_places=6, max_digits=16, null=True)),
                ("unique_key", models.CharField(max_length=128, unique=True)),
                ("active", models.BooleanField(default=True)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("machine", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="field.machine")),
            ],
            options={
                "indexes": [models.Index(fields=["active", "severity"], name="field_maint_active_8b6236_idx")],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("kind__in", ("approaching", "due", "overdue", "scheduled", "breakdown")), ("severity__in", ("info", "warning", "critical"))),
                        name="valid_maintenance_alert",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="RepairExpense",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), editable=False)),
                ("description", models.CharField(max_length=255)),
                ("parts_cost", models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ("labour_cost", models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ("external_cost", models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ("other_cost", models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ("total_cost", models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ("expense_date", models.DateField()),
                ("note", models.CharField(blank=True, default="", max_length=255)),
                ("receipt_ref", models.CharField(blank=True, default="", max_length=128)),
                ("fault", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="field.fault")),
                ("machine", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="field.machine")),
                ("recorded_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("service", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="field.service")),
            ],
            options={
                "indexes": [models.Index(fields=["machine", "expense_date"], name="field_repai_machine_3f7eaf_idx")],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("external_cost__gte", 0),
                            ("labour_cost__gte", 0),
                            ("other_cost__gte", 0),
                            ("parts_cost__gte", 0),
                            ("total_cost", models.F("parts_cost") + models.F("labour_cost") + models.F("external_cost") + models.F("other_cost")),
                        ),
                        name="valid_repair_expense",
                    ),
                ],
            },
        ),
    ]
