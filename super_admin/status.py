from django.contrib import admin, messages
from django.contrib.admin import helpers
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseBadRequest, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.utils import timezone
from simple_history.utils import bulk_update_with_history

from orders.models import Order
from orders.utils.choices import OrderStatus


@admin.action(permissions=["change"], description="Update order status…")
def update_status(modeladmin, request, queryset):
    if "confirm" not in request.POST:
        return TemplateResponse(
            request,
            "admin/status_confirm.html",
            {
                **modeladmin.admin_site.each_context(request),
                "title": "Update order status",
                "ids": list(queryset.values_list("pk", flat=True)),
                "checkbox": helpers.ACTION_CHECKBOX_NAME,
                "statuses": OrderStatus.choices,
            },
        )
    status = request.POST.get("status")
    if status not in OrderStatus.values:
        return HttpResponseBadRequest("Choose a valid order status.")
    label = OrderStatus(status).label
    with transaction.atomic():
        orders = list(queryset.select_related(None).select_for_update().exclude(status=status))
        now = timezone.now()
        for order in orders:
            if not modeladmin.has_change_permission(request, order):
                raise PermissionDenied
            modeladmin.log_change(
                request, order, f"Status changed from {order.get_status_display()} to {label}"
            )
            order.status = status
            order.set_delivered_at()
            order.updated_at = now
        bulk_update_with_history(
            orders,
            Order,
            ["status", "delivered_at", "updated_at"],
            batch_size=250,
            default_user=request.user,
            default_change_reason=f"Bulk status update to {label}",
        )
    messages.success(request, f"Updated {len(orders)} orders to {label}.")
    return HttpResponseRedirect(request.get_full_path())
