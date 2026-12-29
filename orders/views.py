import logging

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_employee.pagination import paginate_queryset
from ai_employee.schema import DetailErrorSerializer
from orders.schema import (
    ORDER_LIST_PARAMETERS,
    OrderDashboardSerializer,
    OrderPageSerializer,
    OrderSerializer,
)
from orders.serializers import OrderValidationSerializer
from orders.utils.dashboard import build_user_dashboard
from orders.utils.order_helpers import (
    create_order_for_user,
    delete_order,
    filter_and_sort_orders,
    get_user_order,
    get_user_orders,
    order_to_dict,
    orders_to_list,
    update_order_for_user,
    validate_filter_values,
)

logger = logging.getLogger(__name__)
ORDER_VALIDATION_ERROR = OpenApiResponse(OpenApiTypes.OBJECT, "Validation errors keyed by field.")
ORDER_EXAMPLE = OpenApiExample(
    "Sample order",
    value={"total_amount": "29.99", "status": "pending"},
    request_only=True,
)


# -------------------------
# Dashboard
# -------------------------
class DashboardAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Orders"],
        summary="Get the order dashboard",
        description="Get order totals, counts by status and carrier, and recent activity.",
        responses={200: OrderDashboardSerializer, 401: DetailErrorSerializer},
    )
    def get(self, request):
        logger.info("Dashboard requested user_id=%s", request.user.id)
        data = build_user_dashboard(request.user)
        return Response(data)


# -------------------------
# List / Create Orders
# -------------------------
class OrderListCreateAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    # -------------------------
    # Fetching Order data
    # -------------------------
    @extend_schema(
        tags=["Orders"],
        operation_id="orders_list",
        summary="List orders",
        description="Browse your orders with pagination, search, filters, and sorting.",
        parameters=ORDER_LIST_PARAMETERS,
        responses={200: OrderPageSerializer, 400: DetailErrorSerializer,
                   401: DetailErrorSerializer, 404: DetailErrorSerializer},
    )
    def get(self, request):
        logger.info(
            "Listing orders user_id=%s query=%s",
            request.user.id,
            dict(request.query_params),
        )

        filter_error = validate_filter_values(request.query_params)
        if filter_error:
            return Response(
                {"detail": filter_error},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = filter_and_sort_orders(
            get_user_orders(request.user),
            request.query_params,
        )
        paginator, page = paginate_queryset(request, queryset, view=self)
        data = orders_to_list(page if page is not None else queryset)

        if page is not None:
            return paginator.get_paginated_response(data)

        return Response(data)

    # -------------------------
    # Creating Order data
    # -------------------------
    @extend_schema(
        tags=["Orders"],
        summary="Create an order",
        description="Create an order for your account. Line items use existing product IDs.",
        request=OrderValidationSerializer,
        examples=[ORDER_EXAMPLE],
        responses={201: OrderSerializer, 400: ORDER_VALIDATION_ERROR,
                   401: DetailErrorSerializer, 404: DetailErrorSerializer},
    )
    def post(self, request):
        logger.info(
            "Creating order user_id=%s payload=%s",
            request.user.id,
            request.data,
        )

        serializer = OrderValidationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order = create_order_for_user(request.user, serializer.validated_data)
        logger.info(
            "Order created id=%s user_id=%s",
            order.id, request.user.id
        )

        return Response(order_to_dict(order), status=status.HTTP_201_CREATED)


# -------------------------
# Order Detail CRUD
# -------------------------
class OrderDetailAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    # -------------------------
    # Fetching single Order
    # -------------------------
    @extend_schema(
        tags=["Orders"],
        summary="Get an order",
        description="Get one of your orders, including its line items.",
        responses={200: OrderSerializer, 401: DetailErrorSerializer, 404: DetailErrorSerializer},
    )
    def get(self, request, pk):
        logger.info("Retrieve order id=%s user_id=%s", pk, request.user.id)

        order = get_user_order(request.user, pk)
        return Response(order_to_dict(order))

    # -------------------------
    # Updating Order data
    # -------------------------
    @extend_schema(
        tags=["Orders"],
        summary="Replace order details",
        description=(
            "Send the full order details, including `total_amount`. Omitted carrier, tracking, "
            "address, and phone fields are cleared. Status can only be changed to `cancelled`, "
            "before the order ships. "
            "Sending `items` replaces the line items. Omitting it keeps the existing items."
        ),
        request=OrderValidationSerializer,
        examples=[ORDER_EXAMPLE],
        responses={200: OrderSerializer, 400: ORDER_VALIDATION_ERROR,
                   401: DetailErrorSerializer, 404: DetailErrorSerializer},
    )
    def put(self, request, pk):
        logger.info(
            "Update order id=%s user_id=%s payload=%s",
            pk,
            request.user.id,
            request.data,
        )

        order = get_user_order(request.user, pk)
        serializer = OrderValidationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order = update_order_for_user(
            order,
            serializer.validated_data,
            partial=False,
        )
        logger.info("Order updated id=%s", order.id)

        return Response(order_to_dict(order))

    @extend_schema(
        tags=["Orders"],
        summary="Update specific order fields",
        description=(
            "Send only the fields to change. If you send `items`, provide the complete "
            "replacement list, or send `[]` to remove all line items. Status can only be changed "
            "to `cancelled`, before the order ships."
        ),
        request=OrderValidationSerializer,
        examples=[OpenApiExample("Cancel", value={"status": "cancelled"}, request_only=True)],
        responses={200: OrderSerializer, 400: ORDER_VALIDATION_ERROR,
                   401: DetailErrorSerializer, 404: DetailErrorSerializer},
    )
    def patch(self, request, pk):
        logger.info(
            "Partial update order id=%s user_id=%s payload=%s",
            pk,
            request.user.id,
            request.data,
        )

        order = get_user_order(request.user, pk)
        serializer = OrderValidationSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        order = update_order_for_user(
            order,
            serializer.validated_data,
            partial=True,
        )
        logger.info("Order patched id=%s", order.id)

        return Response(order_to_dict(order))

    # -------------------------
    # Deleting Order data
    # -------------------------
    @extend_schema(
        tags=["Orders"],
        summary="Delete an order",
        description="Permanently delete one of your orders and its related records.",
        responses={204: None, 401: DetailErrorSerializer, 404: DetailErrorSerializer},
    )
    def delete(self, request, pk):
        logger.info("Delete order id=%s user_id=%s", pk, request.user.id)

        order = get_user_order(request.user, pk)
        deleted_id = delete_order(order)
        logger.info("Order deleted id=%s", deleted_id)

        return Response(status=status.HTTP_204_NO_CONTENT)
