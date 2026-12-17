"""Overview counts and recent records for the current staff member."""

from datetime import datetime, time, timedelta

from django.contrib import admin
from django.db.models import Count, Prefetch, Q, Sum
from django.utils import timezone

from orders.models import OrderItem
from orders.utils.choices import OrderStatus


def get_overview(request, app_list):
    """Use Django's permission-filtered app list and each registered admin's queryset."""
    models = {m["object_name"]: m for app in app_list for m in app["models"]}
    data = {"cards": []}
    for name in ("Order", "RefundRequest", "Conversation", "User"):
        entry = models.get(name)
        if not entry or not entry["admin_url"]:
            continue
        records = admin.site.get_model_admin(entry["model"]).get_queryset(request)
        data["cards"].append({**entry, "count": records.count()})
        if name == "Order":
            data["analytics"] = order_analytics(records)
            data["orders"] = records.select_related("user").order_by("-created_at", "-pk")[:7]
            if models.get("OrderItem", {}).get("admin_url"):
                data["orders"] = data["orders"].prefetch_related(
                    Prefetch("items", queryset=OrderItem.objects.select_related("product"))
                )
                data["show_items"] = True
        if name == "RefundRequest":
            data["refunds"] = records[:4]
        if name == "Conversation":
            data["conversations"] = records.select_related("user")[:4]
    return data


def order_analytics(records):
    """Use local midnight boundaries, including on MySQL without time zone tables."""
    today = timezone.localdate()
    days = [today - timedelta(days=i) for i in reversed(range(7))]
    boundaries = [timezone.make_aware(datetime.combine(day, time.min)) for day in days]
    boundaries.append(timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min)))
    counts = records.filter(created_at__gte=boundaries[0], created_at__lt=boundaries[-1]).aggregate(
        **{
            f"day{i}": Count(
                "pk", filter=Q(created_at__gte=start, created_at__lt=boundaries[i + 1])
            )
            for i, start in enumerate(boundaries[:-1])
        },
        value=Sum("total_amount", filter=~Q(status=OrderStatus.CANCELLED)),
    )
    totals = [counts[f"day{i}"] for i in range(7)]
    peak = max(totals) or 1
    statuses = dict(records.order_by().values_list("status").annotate(n=Count("pk")))
    return {
        "weekly": sum(totals),
        "value": counts["value"] or 0,
        "days": [(day, n, round(n * 100 / peak)) for day, n in zip(days, totals, strict=True)],
        "statuses": [(key, label, statuses.get(key, 0)) for key, label in OrderStatus.choices],
        "total": sum(statuses.values()) or 1,
    }
