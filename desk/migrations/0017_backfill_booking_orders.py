from django.db import migrations


def backfill_orders(apps, schema_editor):
    BookingOrder = apps.get_model("desk", "BookingOrder")
    Request = apps.get_model("desk", "Request")
    for req in Request.objects.filter(farmer__isnull=False, order__isnull=True).order_by("pk"):
        order = BookingOrder.objects.create(
            farmer_id=req.farmer_id,
            phone=req.phone,
            channel=req.channel or "portal",
            note=req.note or "",
        )
        BookingOrder.objects.filter(pk=order.pk).update(created_at=req.created_at)
        Request.objects.filter(pk=req.pk).update(order_id=order.pk)


class Migration(migrations.Migration):
    dependencies = [
        ("desk", "0016_bookingorder_channel_bookingorder_event_id_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill_orders, migrations.RunPython.noop),
    ]
