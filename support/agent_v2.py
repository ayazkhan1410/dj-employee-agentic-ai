from anthropic import Anthropic
from decouple import config
from pathlib import Path

from support.tools import (
    check_delivery_status,
    get_order_details,
    get_refund_history,
)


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
            "Check carrier delivery status for a tracking number. Use this "
            "when the customer asks where a shipment is or wants tracking "
            "updates."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "tracking_number": {
                    "type": "string",
                    "description": "The tracking number of the shipment",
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
