import json
import logging
import urllib.error
import urllib.request
from pathlib import Path

import requests
from django.conf import settings

from support.agent_logs import AgentRunLog
from support.models import Conversation, Message
from support.tools import (
    check_delivery_status,
    get_order_details,
    get_refund_history,
)

logger = logging.getLogger(__name__)

# Support System Prompt (edit support/system_prompt.md)
SUPPORT_SYSTEM_PROMPT = (
    Path(__file__).with_name("system_prompt.md").read_text(encoding="utf-8")
)

# Manager System Prompt (edit support/manager_prompt.md)
MANAGER_SYSTEM_PROMPT = (
    Path(__file__).with_name("manager_prompt.md").read_text(encoding="utf-8")
)

# OpenRouter / OpenAI-style tools (simple dicts)
SUPPORT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_details",
            "description": "Get order details by order ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "integer"},
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_delivery_status",
            "description": "Check delivery status by tracking number.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tracking_number": {"type": "string"},
                },
                "required": ["tracking_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_refund_history",
            "description": "Get refund history by user ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "integer"},
                },
                "required": ["user_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_to_manager",
            "description": (
                "Hand a refund request to the senior manager for a decision "
                "(approve, deny, or risk escalate). Use only after checking "
                "refund history, when the customer wants a refund."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "case_summary": {
                        "type": "string",
                        "description": (
                            "Short case brief for the manager: product/"
                            "order context, customer ask, refund history "
                            "outcome, and any delivery facts that matter."
                        ),
                    },
                },
                "required": ["case_summary"],
            },
        },
    },
]


def execute_tool(
    tool_name,
    tool_input,
    run_log: AgentRunLog | None = None,
):
    log = run_log if run_log is not None else AgentRunLog()
    log.calling_tool(tool_name, tool_input)

    if tool_name == "get_order_details":
        print("=================== CALLING GET ORDER DETAILS ===================")
        result = get_order_details(tool_input["order_id"])
    elif tool_name == "get_refund_history":
        print("=================== CALLING GET REFUND HISTORY ===================")
        result = get_refund_history(tool_input["user_id"])
    elif tool_name == "check_delivery_status":
        print("=================== CALLING CHECK DELIVERY STATUS ===================")
        result = check_delivery_status(tool_input["tracking_number"])
    elif tool_name == "escalate_to_manager":
        print("=================== CALLING ESCALATE TO MANAGER ===================")
        result = manager_support_tool(tool_input["case_summary"])
    else:
        result = None

    log.tool_returned(tool_name, result)
    if run_log is None:
        log.flush()
    return result


def support_agent_tool(conversation_id, order_id, user_id):
    run_log = AgentRunLog()

    # Step 1: load this conversation from DB
    conversation = Conversation.objects.filter(id=conversation_id).first()
    if conversation is None:
        run_log.conversation_missing(conversation_id)
        run_log.flush()
        return "Sorry, I could not find this conversation."
    run_log.set_conversation(conversation)
    run_log.request_received(user_id, order_id, conversation_id)

    # Step 2: pick OpenRouter model from env (first in the list)
    model_name = (
        settings.LANDING_CHAT_MODELS.split(",")[0].strip()
        or "nvidia/nemotron-3.5-super-vl:free"
    )
    api_key = settings.LANDING_CHAT_SUPPORT_API_KEY
    if not api_key:
        run_log.api_key_missing()
        run_log.flush()
        raise ValueError("LANDING_CHAT_SUPPORT_API_KEY is not set")
    run_log.using_model(model_name)

    # Step 3: load previous chat via Message query
    history = []
    past_messages = Message.objects.filter(
        conversation=conversation
    ).order_by("created_at")
    for message in past_messages:
        if not message.content:
            continue
        history.append(
            {
                "role": "user" if message.role == "user" else "assistant",
                "content": message.content,
            }
        )

    latest_user_message = ""
    for item in reversed(history):
        if item["role"] == "user":
            latest_user_message = item["content"]
            break
    run_log.user_message(latest_user_message)
    run_log.chat_context_loaded(max(len(history) - 1, 0))

    # Step 4: start messages with system prompt + previous chat
    messages = [
        {
            "role": "system",
            "content": (
                SUPPORT_SYSTEM_PROMPT
                + f"\n\nThis conversation is about the order "
                f"{order_id} and the user {user_id}"
            ),
        },
        *history,
    ]

    # Step 5: agent loop — call OpenRouter, run tools, append results, repeat
    for round_number in range(1, 6):
        run_log.asking_agent(round_number)
        payload = {
            "model": model_name,
            "messages": messages,
            "tools": SUPPORT_TOOLS,
        }
        request = urllib.request.Request(
            f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            run_log.openrouter_failed(exc.code, body)
            run_log.flush()
            raise

        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        tool_calls = message.get("tool_calls") or []

        # Step 6: if model asked for tools, run them and continue
        if tool_calls:
            tool_names = [
                (call.get("function") or {}).get("name") or "unknown"
                for call in tool_calls
            ]
            run_log.decided_tools(tool_names)
            messages.append(message)

            for tool_call in tool_calls:
                function = tool_call.get("function") or {}
                tool_name = function.get("name")
                raw_args = function.get("arguments") or "{}"
                try:
                    tool_input = json.loads(raw_args)
                except json.JSONDecodeError:
                    run_log.bad_tool_arguments(tool_name, raw_args)
                    tool_input = {}

                result = execute_tool(tool_name, tool_input, run_log)

                # Append tool result so next turn keeps previous chat + data
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.get("id"),
                        "name": tool_name,
                        "content": json.dumps(
                            {
                                "tool": tool_name,
                                "input": tool_input,
                                "result": result,
                            }
                        ),
                    }
                )
            run_log.feeding_tool_results()
            continue

        # Step 7: no tool call → final text reply for the user
        run_log.no_tool_needed(round_number)
        text = (message.get("content") or "").strip()
        if not text:
            run_log.empty_agent_text(round_number)
            run_log.flush()
            return (
                "Sorry, I could not generate a reply. Please try again."
            )

        run_log.agent_reply(text)
        run_log.flush()
        return text

    run_log.max_steps_reached(conversation_id)
    run_log.flush()
    return "Sorry, I could not finish that request. Please try again."


def manager_support_tool(case_summary: str) -> str:
    """Ask the manager for a refund decision on Benjamin's case."""
    # Step 1: pick model + API key
    model_name = (
        settings.LANDING_CHAT_MODELS.split(",")[0].strip()
        or "nvidia/nemotron-3.5-super-vl:free"
    )
    api_key = settings.LANDING_CHAT_SUPPORT_API_KEY
    if not api_key:
        raise ValueError("LANDING_CHAT_SUPPORT_API_KEY is not set")

    # Step 2: build messages (manager prompt + Benjamin's case)
    print("CASE SUMMARY RECEIVED FROM BENJAMIN ===================", case_summary)
    messages = [
        {"role": "system", "content": MANAGER_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"{case_summary}\n\n"
                "Reply with a clear Decision (Approve refund, Deny refund, "
                "or Escalate to risk team) and a short Reason."
            ),
        },
    ]

    # Step 3: manager loop (no tools yet)
    round_number = 0
    max_rounds = 3
    while round_number < max_rounds:
        round_number += 1

        # Step 4: call OpenRouter
        try:
            response = requests.post(
                f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model_name,
                    "messages": messages,
                    "max_tokens": 1024,
                },
                timeout=60,
            )
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as exc:
            body = ""
            if getattr(exc, "response", None) is not None:
                body = exc.response.text
            logger.error(
                "Manager OpenRouter error (round %s): %s %s",
                round_number,
                exc,
                body,
            )
            return (
                "Sorry, the manager could not review this case right now. "
                "Please try again."
            )

        # Step 5: read reply; if empty, try next round
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        content = message.get("content")
        if isinstance(content, str):
            text = content.strip()
        elif isinstance(content, list):
            # Some models return content as a list of text parts
            text = " ".join(
                str(part.get("text") or part.get("content") or part).strip()
                for part in content
                if part
            ).strip()
        else:
            # Free models sometimes put the answer in reasoning instead
            reasoning = (
                message.get("reasoning")
                or message.get("reasoning_content")
                or ""
            )
            text = reasoning.strip() if isinstance(reasoning, str) else ""

        if text:
            return text

        logger.warning(
            "Manager empty reply round=%s finish_reason=%s message=%s error=%s",
            round_number,
            choice.get("finish_reason"),
            message,
            data.get("error"),
        )

    # Step 6: no usable reply after max rounds
    return (
        "Sorry, the manager did not return a decision. Please try again."
    )
