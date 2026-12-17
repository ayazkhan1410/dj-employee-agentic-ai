"""Capture the current state of existing orders without inventing past edits."""

from django.db import migrations
from django.utils import timezone


def capture_baseline(apps, schema_editor):
    alias = schema_editor.connection.alias
    orders = apps.get_model("orders", "Order").objects.using(alias)
    history = apps.get_model("orders", "HistoricalOrder").objects.using(alias)
    pending = orders.exclude(pk__in=history.values("id")).order_by("pk")
    timestamp = timezone.now()
    # Include any previously archived orders. No user is attributed to this snapshot.
    while batch := list(pending.values()[:500]):
        history.bulk_create([
            history.model(
                **row,
                history_date=timestamp,
                history_type="+",
                history_change_reason="Initial snapshot of existing order",
            )
            for row in batch
        ])


class Migration(migrations.Migration):
    dependencies = [("orders", "0004_historicalorder")]
    operations = [migrations.RunPython(capture_baseline, migrations.RunPython.noop)]
