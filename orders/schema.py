from drf_spectacular.utils import OpenApiParameter
from rest_framework import serializers

from accounts.serializers import UserSerializer
from ai_employee.pagination import StandardResultsSetPagination
from ai_employee.schema import ChartCountSerializer, DailyCountSerializer
from orders.utils.choices import Carrier, OrderStatus
from orders.utils.order_helpers import ALLOWED_ORDERING


class OrderItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    product = serializers.IntegerField()
    product_name = serializers.CharField(allow_null=True)
    quantity = serializers.IntegerField()
    price = serializers.CharField(help_text="Decimal amount represented as a string.")
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class OrderSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    carrier = serializers.ChoiceField(choices=Carrier.choices, allow_null=True, allow_blank=True)
    carrier_display = serializers.CharField(allow_null=True)
    tracking_number = serializers.CharField(allow_null=True, allow_blank=True)
    shipping_address = serializers.CharField(allow_null=True, allow_blank=True)
    customer_phone = serializers.CharField(allow_null=True, allow_blank=True)
    total_amount = serializers.CharField(help_text="Decimal amount represented as a string.")
    status = serializers.ChoiceField(choices=OrderStatus.choices)
    status_display = serializers.CharField()
    items = OrderItemSerializer(many=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class OrderPageSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = OrderSerializer(many=True)


class OrderDashboardSummarySerializer(serializers.Serializer):
    order_count = serializers.IntegerField()
    revenue = serializers.CharField(help_text="Decimal amount represented as a string.")
    pending_count = serializers.IntegerField()
    processing_count = serializers.IntegerField()
    shipped_count = serializers.IntegerField()
    delivered_count = serializers.IntegerField()
    cancelled_count = serializers.IntegerField()


class OrderDashboardChartsSerializer(serializers.Serializer):
    status = ChartCountSerializer(many=True)
    carriers = ChartCountSerializer(many=True)
    volume = DailyCountSerializer(many=True)


class OrderDashboardAccountSerializer(UserSerializer):
    class Meta(UserSerializer.Meta):
        fields = (*UserSerializer.Meta.fields, "date_joined")


class OrderDashboardSerializer(serializers.Serializer):
    summary = OrderDashboardSummarySerializer()
    charts = OrderDashboardChartsSerializer()
    recent_orders = OrderSerializer(many=True)
    account = OrderDashboardAccountSerializer()


ORDER_LIST_PARAMETERS = [
    OpenApiParameter("page", int, description="Page number, starting at 1."),
    OpenApiParameter(
        "page_size",
        int,
        description=(
            f"Orders per page. Default {StandardResultsSetPagination.page_size}, "
            f"maximum {StandardResultsSetPagination.max_page_size}."
        ),
    ),
    OpenApiParameter("status", str, enum=OrderStatus.values),
    OpenApiParameter("carrier", str, enum=Carrier.values),
    OpenApiParameter("search", str, description="Search tracking number, address, or phone."),
    OpenApiParameter("tracking_number", str, description="Match part of a tracking number."),
    OpenApiParameter("shipping_address", str, description="Match part of a shipping address."),
    OpenApiParameter("customer_phone", str, description="Match part of a phone number."),
    OpenApiParameter("min_total", str, description="Minimum order total, inclusive (e.g. 25.00)."),
    OpenApiParameter("max_total", str, description="Maximum order total, inclusive (e.g. 50.00)."),
    OpenApiParameter("created_after", str, description="Earliest creation date or ISO timestamp."),
    OpenApiParameter("created_before", str, description="Latest creation date or ISO timestamp."),
    OpenApiParameter(
        "ordering",
        str,
        enum=sorted(ALLOWED_ORDERING),
        description="Sort by a field. Prefix it with `-` for descending order.",
        default="-created_at",
    ),
]
