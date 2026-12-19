from django.db import migrations


def create_gate(apps, schema_editor):
    gate = apps.get_model("desk", "Gate")
    gate.objects.using(schema_editor.connection.alias).get_or_create(
        pk=1, defaults={"label": "business"}
    )


class Migration(migrations.Migration):
    dependencies = [("desk", "0001_initial")]
    operations = [migrations.RunPython(create_gate, migrations.RunPython.noop)]
