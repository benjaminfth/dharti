from django.db import migrations, models


def set_bundle_defaults(apps, schema_editor):
    equipment_types = apps.get_model("desk", "EquipmentType").objects.using(schema_editor.connection.alias)
    equipment_types.filter(behavior__in=("rotavator", "drill")).update(requires_tractor=True)
    equipment_types.filter(behavior="tool").update(requires_operator=False)


class Migration(migrations.Migration):

    dependencies = [
        ("desk", "0012_merge_equipment_farmer"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="equipmenttype",
            name="equipment_type_rules",
        ),
        migrations.RemoveConstraint(
            model_name="business",
            name="single_business_rates",
        ),
        migrations.RemoveConstraint(
            model_name="deal",
            name="deal_terms",
        ),
        migrations.RemoveConstraint(
            model_name="request",
            name="request_values",
        ),
        migrations.AddField(
            model_name="equipmenttype",
            name="bookable",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="equipmenttype",
            name="rate",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=16, null=True),
        ),
        migrations.AddField(
            model_name="equipmenttype",
            name="requires_operator",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="equipmenttype",
            name="requires_tractor",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="business",
            name="tractor",
            field=models.DecimalField(decimal_places=2, default="800.00", max_digits=16),
        ),
        migrations.AddConstraint(
            model_name="equipmenttype",
            constraint=models.CheckConstraint(
                condition=models.Q(("behavior__in", ("tractor", "rotavator", "drill", "combine", "reaper", "tool")), ("position__gt", 0))
                & (models.Q(("requires_tractor", False)) | models.Q(("behavior__in", ("rotavator", "drill"))))
                & (models.Q(("rate__isnull", True)) | models.Q(("rate__gt", 0))),
                name="equipment_type_rules",
            ),
        ),
        migrations.AddConstraint(
            model_name="business",
            constraint=models.CheckConstraint(
                condition=models.Q(("combine__gt", 0), ("drill__gt", 0), ("id", 1), ("rotavator__gt", 0), ("tool__gt", 0), ("tractor__gt", 0)),
                name="single_business_rates",
            ),
        ),
        migrations.AddConstraint(
            model_name="deal",
            constraint=models.CheckConstraint(
                condition=models.Q(("rate__gt", 0)) & ~models.Q(("service", "")),
                name="deal_terms",
            ),
        ),
        migrations.AddConstraint(
            model_name="request",
            constraint=models.CheckConstraint(
                condition=models.Q(("duration__gt", 0), ("rate__gt", 0), ("travel__gte", 0)) & ~models.Q(("service", "")),
                name="request_values",
            ),
        ),
        migrations.RunPython(set_bundle_defaults, migrations.RunPython.noop),
    ]
