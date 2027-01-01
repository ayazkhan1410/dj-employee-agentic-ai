from typing import Annotated

from langchain.tools import InjectedToolArg, tool

from support.utils.agent_v2 import (
    manager_support_agent_v2,
    risk_support_agent_v2,
)
from support.utils.tools import (
    check_delivery_status as _check_delivery_status,
    get_order_details as _get_order_details,
    get_refund_history as _get_refund_history,
    get_user_refund_risk as _get_user_refund_risk,
    search_knowledge_base as _search_knowledge_base,
)

# Hidden from the model: the agent loop must add these from the signed-in session.
InjectedId = Annotated[int, InjectedToolArg]


@tool
def get_order_details(order_id: int) -> dict:
    """
    Fetch complete order details including status, tracking
    number, and days since the order was placed. Use this when
    the customer mentions their order or complains about delivery.
    """
    return _get_order_details(order_id)


@tool
def get_refund_history(user_id: int) -> dict:
    """
    Fetch complete refund history for a given user. Use this when
    the customer asks about their refund status or history.
    """
    return _get_refund_history(user_id)


@tool
def check_delivery_status(tracking_number: str) -> dict:
    """
    Check carrier and current delivery status for a tracking
    number. Use this after the order has a tracking number.
    """
    return _check_delivery_status(tracking_number)


@tool
def search_knowledge_base(query: str) -> dict:
    """
    Search Brightcart's company documents: product FAQ, refund
    policy and warranty policy. Use this when the customer asks a
    general question about products, returns, refunds, exchanges or
    warranty. Do not use it for order status or refund history.
    Pass a short, clear search query, including the product name
    if there is one.
    """
    return _search_knowledge_base(query)


@tool
def escalate_to_manager(
    case_summary: str, user_id: InjectedId, conversation_id: InjectedId
) -> str:
    """
    Hand a refund request to the senior manager for a decision
    (approve, deny, or risk escalate). Use only after checking
    refund history, when the customer wants a refund. The case
    summary is a short brief: product/order context, customer ask,
    refund history outcome, and any delivery facts that matter.
    """
    return manager_support_agent_v2(case_summary, user_id, conversation_id)


@tool
def escalate_to_risk(user_id: InjectedId, conversation_id: InjectedId) -> str:
    """
    Ask the risk agent to review the current customer's refund
    history when the case shows a suspicious pattern. Use the
    risk verdict and its supporting signals in your decision.
    """
    return risk_support_agent_v2(user_id, conversation_id)


@tool
def get_user_refund_risk(user_id: int) -> dict:
    """
    Fetch refund requests by status, total orders, share of orders
    with requests of any status, requests in the last 90 days,
    and customer reasons. This does not report payouts.
    """
    return _get_user_refund_risk(user_id)
