# Generated for WhatsApp voice conversation state and exact-once message processing

import django.db.models.deletion
import django.db.models.functions.datetime
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('desk', '0013_request_booking_reference'),
    ]

    operations = [
        migrations.CreateModel(
            name='WhatsAppConversation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), editable=False)),
                ('account', models.CharField(max_length=32)),
                ('phone', models.CharField(db_index=True, max_length=20)),
                ('session', models.JSONField(default=dict)),
                ('version', models.PositiveIntegerField(default=1)),
                ('processing_token', models.UUIDField(blank=True, null=True)),
                ('processing_started_at', models.DateTimeField(blank=True, null=True)),
                ('last_message_id', models.CharField(blank=True, max_length=512)),
                ('last_reply', models.TextField(blank=True)),
                ('last_error', models.CharField(blank=True, max_length=64)),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=('account', 'phone'), name='unique_wa_conversation')],
            },
        ),
        migrations.CreateModel(
            name='WhatsAppProcessedMessage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), editable=False)),
                ('account', models.CharField(max_length=32)),
                ('message_id', models.CharField(max_length=512)),
                ('phone', models.CharField(db_index=True, max_length=20)),
                ('status', models.CharField(default='claimed', max_length=32)),
                ('reply', models.TextField(blank=True)),
                ('error', models.CharField(blank=True, max_length=64)),
                ('notice', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to='desk.notice')),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=('account', 'message_id'), name='unique_wa_processed_msg')],
            },
        ),
    ]
