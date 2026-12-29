# Shared tool definitions. The legacy agent converts them to Chat Completions format.
SUPPORT_TOOLS = [
    {
        "name": "get_order_details",
        "description": (
            "Fetch complete order details including status, tracking "
            "number, and days since the order was placed. Use this when "
            "the customer mentions their order or complains about delivery."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "integer",
                    "description": "The id of the order"
                },
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "get_refund_history",
        "description": (
            "Fetch complete refund history for a given user. Use this when "
            "the customer asks about their refund status or history."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {
                    "type": "integer",
                    "description": "The id of the user",
                },
            },
            "required": ["user_id"],
        },
    },
    {
        "name": "check_delivery_status",
        "description": (
            "Check carrier and current delivery status for a tracking "
            "number. Use this after the order has a tracking number."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "tracking_number": {
                    "type": "string",
                    "description": "The carrier tracking number",
                },
            },
            "required": ["tracking_number"],
        },
    },
    {
        "name": "escalate_to_manager",
        "description": (
            "Hand a refund request to the senior manager for a decision "
            "(approve, deny, or risk escalate). Use only after checking "
            "refund history, when the customer wants a refund."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "case_summary": {
                    "type": "string",
                    "description": (
                        "Short case brief for the manager: product/order context, "
                        "customer ask, refund history outcome, and any delivery "
                        "facts that matter."
                    ),
                },
            },
            "required": ["case_summary"],
        },
    },
    {
        "name": "search_knowledge_base",
        "description": (
            "Search Brightcart's company documents: product FAQ, refund "
            "policy and warranty policy. Use this when the customer asks a "
            "general question about products, returns, refunds, exchanges or "
            "warranty. Do not use it for order status or refund history."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "The customer's question as a short, clear search "
                        "query, including the product name if there is one"
                    ),
                },
            },
            "required": ["query"],
        },
    },
]


MANAGER_TOOLS = [
    {
        "name": "escalate_to_risk",
        "description": (
            "Ask the risk agent to review the current customer's refund "
            "history when the case shows a suspicious pattern. Use the "
            "risk verdict and its supporting signals in your decision."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False,
        },
    },
]


RISK_TOOLS = [
    {
        "name": "get_user_refund_risk",
        "description": (
            "Fetch refund requests by status, total orders, share of orders "
            "with requests of any status, requests in the last 90 days, "
            "and customer reasons. This does not report payouts."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {
                    "type": "integer",
                    "description": "The id of the user",
                },
            },
            "required": ["user_id"],
        },
    },
]


# # save_manager_decision() --> store the decision so later turns see it
# def save_manager_decision(order_id, case_summary, decision):
#     lines = decision.strip().lower().splitlines()
#     first_line = lines[0] if lines else ""
#     if "approve" in first_line:
#         status = RefundStatus.APPROVED
#     elif "deny" in first_line:
#         status = RefundStatus.REJECTED
#     elif "risk" in first_line:
#         status = RefundStatus.PENDING  # risk team still has to decide
#     else:
#         return  # manager failed: change nothing

#     refund = (
#         RefundRequest.objects.filter(order_id=order_id)
#         .order_by("-created_at")
#         .first()
#     )
#     if refund is None:
#         RefundRequest.objects.create(
#             order_id=order_id, reason=case_summary[:2000], status=status
#         )
#     else:
#         refund.status = status
#         refund.save(update_fields=["status", "updated_at"])
