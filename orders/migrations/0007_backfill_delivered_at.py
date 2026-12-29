"""Estimate delivery dates for orders delivered before delivered_at existed."""

from django.db import migrations
from django.db.models import F


def backfill(apps, schema_editor):
    # updated_at is the latest the order can have been delivered, so this never shortens
    # a customer's refund window.
    apps.get_model("orders", "Order").objects.using(schema_editor.connection.alias).filter(
        status="delivered", delivered_at__isnull=True
    ).update(delivered_at=F("updated_at"))


class Migration(migrations.Migration):
    dependencies = [("orders", "0006_order_delivered_at")]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
