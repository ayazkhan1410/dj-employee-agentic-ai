from django.contrib import admin
from django.http import HttpResponseNotAllowed
from django.utils.html import format_html
from simple_history.admin import SimpleHistoryAdmin

from orders.models import Category, Order, OrderItem, Product, RefundRequest
from super_admin.display import RecordAdmin, badge, identity, money, preview
from super_admin.status import update_status


@admin.register(Category)
class CategoryAdmin(RecordAdmin):
    list_display = ("name", "summary", "created")
    search_fields = ("name", "description")
    fields = ("name", "description", "created_at", "updated_at")

    @admin.display(description="Description")
    def summary(self, obj):
        return preview(obj.description)


@admin.register(Product)
class ProductAdmin(RecordAdmin):
    list_display = ("name", "category", "unit_price", "stock", "created")
    list_filter = ("in_stock", "category")
    list_select_related = ("category",)
    search_fields = ("name", "category__name", "description")
    fields = ("category", "name", "description", "price", "in_stock", "created_at", "updated_at")

    @admin.display(description="Price", ordering="price")
    def unit_price(self, obj):
        return money(obj.price)

    @admin.display(description="Stock", ordering="in_stock")
    def stock(self, obj):
        return badge("available", "In stock") if obj.in_stock else badge("out", "Out of stock")


@admin.register(Order)
class OrderAdmin(RecordAdmin, SimpleHistoryAdmin):
    object_history_form_template = "admin/order_revision.html"
    history_list_display = ("status", "total_amount")

    actions = (*RecordAdmin.actions, update_status)
    list_display = ("reference", "customer", "created", "status_label", "shipping", "total")
    list_filter = ("status", "carrier", "created_at")
    list_select_related = ("user",)
    search_fields = (
        "=id",
        "tracking_number",
        "customer_phone",
        "=user__id",
        "user__username",
        "user__email",
        "user__first_name",
        "user__last_name",
    )
    search_help_text = "Search by order ID, customer or tracking number"
    raw_id_fields = ("user",)
    fieldsets = (
        ("Order details", {"fields": ("user", "status", "total_amount")}),
        (
            "Shipping",
            {
                "fields": (
                    "carrier", "tracking_number", "delivered_at", "shipping_address",
                    "customer_phone",
                )
            },
        ),
        ("Record history", {"fields": ("created_at", "updated_at")}),
    )

    def history_form_view(self, request, object_id, version_id, extra_context=None):
        # Reversions must never bypass the recycle bin or change an order via a snapshot.
        if request.method not in {"GET", "HEAD"}:
            return HttpResponseNotAllowed(["GET", "HEAD"])
        context = {**(extra_context or {}), "opts": self.opts, "version_id": version_id}
        return super().history_form_view(request, object_id, version_id, context)

    @admin.display(description="Order", ordering="pk")
    def reference(self, obj):
        return f"#{obj.pk}"

    @admin.display(description="Shipping", ordering="carrier")
    def shipping(self, obj):
        return format_html(
            "{}<small>{}</small>", obj.get_carrier_display() or "—", obj.tracking_number or ""
        )

    @admin.display(description="Total", ordering="total_amount")
    def total(self, obj):
        return money(obj.total_amount)


@admin.register(OrderItem)
class OrderItemAdmin(RecordAdmin):
    list_display = ("id", "order_number", "product", "quantity", "unit_price", "created")
    list_select_related = ("product",)
    list_filter = ("order",)
    search_fields = ("=order__id", "product__name")
    fields = ("order", "product", "quantity", "price", "created_at", "updated_at")
    autocomplete_fields = ("order", "product")

    @admin.display(description="Unit price", ordering="price")
    def unit_price(self, obj):
        return money(obj.price)


@admin.register(RefundRequest)
class RefundRequestAdmin(RecordAdmin):
    list_display = ("reference", "order_number", "customer", "status_label", "summary", "created")
    list_select_related = ("order__user",)
    list_filter = ("status", "created_at")
    search_fields = (
        "=id",
        "=order__id",
        "order__user__email",
        "order__user__username",
        "order__user__first_name",
        "order__user__last_name",
        "reason",
    )
    search_help_text = "Search by refund ID, order, customer or reason"
    fields = ("order", "reason", "status", "created_at", "updated_at")
    autocomplete_fields = ("order",)

    @admin.display(description="Refund", ordering="pk")
    def reference(self, obj):
        return f"#{obj.pk}"

    @admin.display(description="Customer", ordering="order__user__username")
    def customer(self, obj):
        return identity(obj.order.user)

    @admin.display(description="Reason")
    def summary(self, obj):
        return preview(obj.reason, 75)
