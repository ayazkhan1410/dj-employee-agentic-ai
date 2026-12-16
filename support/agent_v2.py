import traceback

from anthropic import Anthropic
from decouple import config
from pathlib import Path

from support.tools import (
    check_delivery_status,
    get_order_details,
    get_refund_history,
)

from orders.models import RefundRequest
from orders.utils.choices import RefundStatus
from support.models import Conversation

client = Anthropic(
    api_key=config("ANTHROPIC_API_KEY"),
)

anthropic_haiku_model = config("CLAUDE_MODEL_HAIKU")


# Support System Prompt --> Benjamin job description
SUPPORT_SYSTEM_PROMPT = (
    Path(__file__).with_name("system_prompt.md").read_text(encoding="utf-8")
)

MANAGER_SYSTEM_PROMPT = (
    Path(__file__).with_name("manager_prompt.md").read_text(encoding="utf-8")
)

MAX_AGENT_ROUNDS = 6  # stops a runaway tool loop from burning API calls
FALLBACK_REPLY = (
    "Sorry, I could not complete that right now. Please try again or "
    "email support@brightcart.com."
)
MANAGER_FALLBACK = "The manager could not return a decision."


# SUPPORT TOOLS --> Tool schemas, that ai agent will read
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
    }
]


# RISK TOOLS --> schema for the risk agent
RISK_TOOLS = [
    {
        "name": "get_user_refund",
        "description": (
            "Fetch this user's refund pattern: totals by status, order "
            "count, share of orders with a refund, refunds in the last "
            "90 days, and the reasons given. Use this to judge risk."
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


# save_manager_decision() --> store the decision so later turns see it
def save_manager_decision(order_id, case_summary, decision):
    lines = decision.strip().lower().splitlines()
    first_line = lines[0] if lines else ""
    if "approve" in first_line:
        status = RefundStatus.APPROVED
    elif "deny" in first_line:
        status = RefundStatus.REJECTED
    elif "risk" in first_line:
        status = RefundStatus.PENDING  # risk team still has to decide
    else:
        return  # manager failed: change nothing

    refund = (
        RefundRequest.objects.filter(order_id=order_id)
        .order_by("-created_at")
        .first()
    )
    if refund is None:
        RefundRequest.objects.create(
            order_id=order_id, reason=case_summary[:2000], status=status
        )
    else:
        refund.status = status
        refund.save(update_fields=["status", "updated_at"])


# execute_tool() --> bridge between claude and python functions
# order_id comes from the server session, never from the model
def execute_tool(tool_name, tool_input, order_id=None):
    print(f"EXECUTING TOOL ===== {tool_name} | input={tool_input}")

    if tool_name == "get_order_details":
        return get_order_details(tool_input["order_id"])

    if tool_name == "get_refund_history":
        return get_refund_history(tool_input["user_id"])

    if tool_name == "check_delivery_status":
        return check_delivery_status(tool_input["tracking_number"])

    if tool_name == "escalate_to_manager":
        case_summary = tool_input["case_summary"]
        print("ESCALATING TO MANAGER ======", case_summary)
        decision = manager_support_agent_v2(case_summary)
        print("MANAGER DECISION =====", decision)
        if order_id is not None:
            save_manager_decision(order_id, case_summary, decision)
        return decision

    else:
        raise ValueError(f"Unknown tool: {tool_name}")


# agent loop --> while loop that loops until task is done
def support_agent_v2(conversation_id, order_id, user_id):
    try:
        conversation_messages = []

        conversation = Conversation.objects.get(id=conversation_id)
        for msg in conversation.messages.order_by("created_at"):
            conversation_messages.append({
                "role": msg.role,
                "content": msg.content
            })

        system = (
            f"{SUPPORT_SYSTEM_PROMPT}\n\n"
            f"This conversation is about order {order_id} and user {user_id}. "
        )

        for _ in range(MAX_AGENT_ROUNDS):
            response = client.messages.create(
                model=config("CLAUDE_MODEL_HAIKU"),
                max_tokens=1024,
                system=system,
                tools=SUPPORT_TOOLS,
                messages=conversation_messages,
            )

            if response.stop_reason == "end_turn":
                return "\n".join(
                    block.text
                    for block in response.content
                    if block.type == "text"
                )

            if response.stop_reason != "tool_use":
                raise RuntimeError(
                    f"Unexpected stop reason: {response.stop_reason}"
                )

            tool_results = []

            for block in response.content:
                if block.type == "tool_use":
                    result = execute_tool(block.name, block.input, order_id)

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(result),
                    })

            conversation_messages.append({
                "role": "assistant",
                "content": response.content,
            })
            conversation_messages.append({
                "role": "user",
                "content": tool_results,
            })
        return FALLBACK_REPLY
    except Exception as e:
        traceback.print_exc()
        print("ERROR IN SUPPORT AGENT ==========", str(e))
        # Never show raw errors to the customer
        return FALLBACK_REPLY


# manager loop --> while loop that loops until task is done
def manager_support_agent_v2(case_summary):
    try:
        manager_messages = []

        manager_messages = [{
            "role": "user",
            "content": case_summary
        }]

        for _ in range(MAX_AGENT_ROUNDS):
            response = client.messages.create(
                model=config("CLAUDE_MODEL_HAIKU"),
                max_tokens=1024,
                system=MANAGER_SYSTEM_PROMPT,
                messages=manager_messages,
            )

            if response.stop_reason == "end_turn":
                return "\n".join(
                    block.text
                    for block in response.content
                    if block.type == "text"
                )

            if response.stop_reason != "tool_use":
                raise RuntimeError(
                    f"Unexpected stop reason: {response.stop_reason}"
                )

            tool_results = []

            for block in response.content:
                if block.type == "tool_use":
                    result = execute_tool(block.name, block.input)

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(result),
                    })

            manager_messages.append({
                "role": "assistant",
                "content": response.content,
            })
            manager_messages.append({
                "role": "user",
                "content": tool_results,
            })
        return MANAGER_FALLBACK
    except Exception as e:
        traceback.print_exc()
        print("ERROR IN MANAGER AGENT ==========", str(e))
        return MANAGER_FALLBACK
