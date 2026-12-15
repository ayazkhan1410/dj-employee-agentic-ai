import traceback

from anthropic import Anthropic
from decouple import config
from pathlib import Path

from support.tools import (
    check_delivery_status,
    get_order_details,
    get_refund_history,
)

from support.models import Conversation

client = Anthropic(
    api_key=config("ANTHROPIC_API_KEY"),
)

anthropic_haiku_model = config("CLAUDE_MODEL_HAIKU")


# Support System Prompt --> Benjamin job description
SUPPORT_SYSTEM_PROMPT = (
    Path(__file__).with_name("system_prompt.md").read_text(encoding="utf-8")
)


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
]


# execute_tool() --> bridge between claude and python functions
def execute_tool(tool_name, tool_input):
    if tool_name == "get_order_details":
        return get_order_details(tool_input["order_id"])

    if tool_name == "get_refund_history":
        return get_refund_history(tool_input["user_id"])

    if tool_name == "check_delivery_status":
        return check_delivery_status(tool_input["tracking_number"])

    else:
        raise ValueError(f"Unknown tool: {tool_name}")


# agent loop --> while loop that loops until task is done
def support_agent_tool_v2(conversation_id, order_id, user_id):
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

        while True:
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
                    result = execute_tool(block.name, block.input)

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
    except Exception as e:
        traceback.print_exc()
        print("ERROR IN SUPPORT AGENT ==========", str(e))
        return str(e)
