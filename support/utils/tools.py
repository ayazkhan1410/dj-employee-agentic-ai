from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from orders.models import Order, RefundRequest
from orders.utils.choices import OrderStatus, RefundStatus
from support.rag import query_document


def get_order_details(order_id):
    try:
        order = Order.objects.prefetch_related(
            "items__product"
        ).get(pk=order_id)
    except (Order.DoesNotExist, TypeError, ValueError):
        return f"Order with id {order_id} does not exist"

    order_items = [
        {
            "product_name": item.product.name,
            "product_price": str(item.price),
            "product_quantity": item.quantity,
        }
        for item in order.items.all()
    ]
    product_names = [item["product_name"] for item in order_items]
    # An order moved back from delivered keeps its date, so only report it while delivered.
    delivered_at = order.delivered_at if order.status == OrderStatus.DELIVERED else None
    # Friendly label for chat replies (prefer product names over "order 3").
    if not product_names:
        order_label = f"Order #{order.pk}"
    elif len(product_names) == 1:
        order_label = product_names[0]
    else:
        order_label = ", ".join(product_names)

    return {
        # -------------------
        # Order Details
        # -------------------
        "order_id": order.pk,
        "order_label": order_label,
        "product_names": product_names,
        "order_tracking_number": order.tracking_number,
        "order_date": order.created_at.strftime("%Y-%m-%d"),
        "order_status": order.status,
        "order_carrier": order.carrier,
        "order_date_since_days": (timezone.now() - order.created_at).days,
        "delivered_date": delivered_at.strftime("%Y-%m-%d") if delivered_at else None,
        "days_since_delivery": (timezone.now() - delivered_at).days if delivered_at else None,

        # -------------------
        # Customer Details
        # -------------------
        "customer_phone": order.customer_phone,
        "customer_shipping_address": order.shipping_address,
        "total_amount": str(order.total_amount),

        # -------------------
        # Order Items
        # -------------------
        "order_items": order_items,
    }


def get_refund_history(user_id):
    try:
        refund_requests = (
            RefundRequest.objects.filter(order__user_id=user_id)
            .select_related("order")
            .prefetch_related("order__items__product")
            .order_by("-created_at")
        )

        history = [
            {
                # -------------------
                # Refund Request Details
                # -------------------
                "refund_request_id": refund_request.pk,
                "refund_request_date": refund_request.created_at.strftime(
                    "%Y-%m-%d"
                ),
                "refund_request_status": refund_request.status,
                "refund_request_reason": refund_request.reason,

                # -------------------
                # Order Details
                # -------------------
                "refund_request_order_id": refund_request.order.pk,
                "refund_request_product_names": [
                    item.product.name
                    for item in refund_request.order.items.all()
                ],
            }
            for refund_request in refund_requests
        ]
        return {
            "total_refund_requests": len(history),
            "refund_requests": history,
        }
    except Exception as e:
        return f"Error getting refund history: {e}"


def check_delivery_status(tracking_number):
    try:
        order = Order.objects.prefetch_related("items__product").get(
            tracking_number=tracking_number
        )
    except (Order.DoesNotExist, TypeError, ValueError):
        return f"Order with tracking number {tracking_number} does not exist"
    except Exception as e:
        return f"Error checking delivery status: {e}"

    product_names = [item.product.name for item in order.items.all()]
    if not product_names:
        order_label = f"Order #{order.pk}"
    elif len(product_names) == 1:
        order_label = product_names[0]
    else:
        order_label = ", ".join(product_names)

    return {
        "tracking_number": order.tracking_number,
        "carrier": order.carrier,
        "delivery_status": order.status,
        "last_updated": order.updated_at.strftime("%Y-%m-%d %H:%M:%S"),
        "order_label": order_label,
        "product_names": product_names,
    }


def get_user_refund_risk(user_id):
    refund_reqs = RefundRequest.objects.filter(order__user_id=user_id)
    cutoff = timezone.now() - timedelta(days=90)
    counts = refund_reqs.aggregate(
        total_refund_requests=Count("id"),
        orders_with_refunds=Count("order_id", distinct=True),
        refunds_last_90_days=Count("id", filter=Q(created_at__gte=cutoff)),
        denied_refunds_count=Count("id", filter=Q(status=RefundStatus.REJECTED)),
        approved_refunds_count=Count("id", filter=Q(status=RefundStatus.APPROVED)),
        pending_refunds_count=Count("id", filter=Q(status=RefundStatus.PENDING)),
    )

    total_orders = Order.objects.filter(user_id=user_id).count()
    refund_order_rate_pct = (
        round(counts["orders_with_refunds"] / total_orders * 100, 2)
        if total_orders else 0
    )

    return {
        **counts,
        "user_id": user_id,
        "user_total_orders_count": total_orders,
        "refund_order_rate_pct": refund_order_rate_pct,
        "refund_reasons": list(
            refund_reqs.exclude(reason__isnull=True)
            .exclude(reason="")
            .values_list("reason", flat=True)
        )
    }


def search_knowledge_base(query):
    result = query_document(query)
    return {
        "result": result
    }
