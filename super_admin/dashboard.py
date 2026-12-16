"""Overview counts and recent records for the current staff member."""

from django.contrib import admin
from django.db.models import Prefetch

from orders.models import OrderItem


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
