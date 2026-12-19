from django.db import migrations


def create_gate(apps, schema_editor):
    gate = apps.get_model("desk", "Gate")
    # Dev3 originally recorded 0001_initial for the WhatsApp inbox alone.
    # Restore the two historical main models before seeding the gate there.
    tables = schema_editor.connection.introspection.table_names()
    if "desk_whatsappevent" in tables and gate._meta.db_table not in tables:
        schema_editor.create_model(gate)
        schema_editor.create_model(apps.get_model("desk", "Event"))

    gate.objects.using(schema_editor.connection.alias).get_or_create(
        pk=1, defaults={"label": "business"}
    )


class Migration(migrations.Migration):
    dependencies = [("desk", "0001_initial")]
    operations = [migrations.RunPython(create_gate, migrations.RunPython.noop)]
