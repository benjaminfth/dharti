from django.db import migrations, models


class CreateInbox(migrations.CreateModel):
    """Adopt the identical inbox created by Dev3's original 0001 without losing messages."""

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        model = to_state.apps.get_model(app_label, self.name)
        if model._meta.db_table not in schema_editor.connection.introspection.table_names():
            super().database_forwards(app_label, schema_editor, from_state, to_state)


class Migration(migrations.Migration):
    dependencies = [("desk", "0003_desk_records")]

    operations = [
        CreateInbox(
            name="WhatsAppEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("account", models.CharField(max_length=32)),
                ("message_id", models.CharField(max_length=512)),
                ("kind", models.CharField(max_length=64)),
                ("payload", models.JSONField()),
                ("received_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"unique_together": {("account", "message_id", "kind")}},
        ),
    ]
