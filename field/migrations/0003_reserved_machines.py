from django.db import migrations


def link_reserved_machines(apps, schema_editor):
    db = schema_editor.connection.alias
    Gate = apps.get_model("desk", "Gate")
    Slot = apps.get_model("desk", "Slot")
    Machine = apps.get_model("field", "Machine")
    Gate.objects.using(db).select_for_update().get(pk=1)
    resources = Slot.objects.using(db).filter(
        reason="booking", released=None, request__state="reserved",
        resource__kind__in=["tractor", "combine", "reaper"],
    ).values_list("resource_id", flat=True).distinct()
    for resource_id in resources:
        Machine.objects.using(db).get_or_create(resource_id=resource_id)


class Migration(migrations.Migration):
    dependencies = [("field", "0002_fill")]
    operations = [migrations.RunPython(link_reserved_machines, migrations.RunPython.noop)]
