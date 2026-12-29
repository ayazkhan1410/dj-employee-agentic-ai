from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0005_order_history_baseline")]
    operations = [
        migrations.AddField(
            model_name=name,
            name="delivered_at",
            field=models.DateTimeField(blank=True, null=True),
        )
        for name in ("order", "historicalorder")
    ]
