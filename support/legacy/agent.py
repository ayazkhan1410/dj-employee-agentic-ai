import json
import logging
from pathlib import Path

import requests
from django.conf import settings

from support.legacy.agent_logs import AgentRunLog
from support.models import Conversation
from support.utils import agent_tools
from support.utils.execute_tool import execute_tool
from support.utils.tools import get_user_refund_risk

logger = logging.getLogger("support.agent")
PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompts"
SUPPORT_SYSTEM_PROMPT = (PROMPT_DIR / "system_prompt.md").read_text(encoding="utf-8")
MANAGER_SYSTEM_PROMPT = (PROMPT_DIR / "manager_prompt.md").read_text(encoding="utf-8")
RISK_SYSTEM_PROMPT = (PROMPT_DIR / "risk_prompt.md").read_text(encoding="utf-8")

MANAGER_FALLBACK = "The manager could not return a decision."
RISK_FALLBACK = "The risk analyst could not return a verdict."
FALLBACK_REPLY = "Sorry, I could not finish that request. Please try again."


def openai_tools(tools):
    """Use the same tool definitions as Claude in Chat Completions format."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["input_schema"],
            },
        }
        for tool in tools
    ]


SUPPORT_TOOLS = openai_tools(agent_tools.SUPPORT_TOOLS)
MANAGER_TOOLS = openai_tools(agent_tools.MANAGER_TOOLS)
RISK_TOOLS = openai_tools(agent_tools.RISK_TOOLS)


def chat_completion(messages, tools, max_tokens=1024):
    """Send one turn to the selected provider. Never retry a truncated response."""
    if settings.OPENAI_MODEL:
        url = "https://api.openai.com/v1/chat/completions"
        key = settings.OPENAI_API_KEY
        model = settings.OPENAI_MODEL
        limit = {"max_completion_tokens": max_tokens}
    else:
        url = f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions"
        key = settings.LANDING_CHAT_SUPPORT_API_KEY
        model = settings.LANDING_CHAT_MODELS.split(",")[0].strip()
        limit = {"max_tokens": max_tokens}

    if not key or not model:
        raise ValueError("The selected provider needs an API key and a model.")

    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {key}"},
        json={"model": model, "messages": messages, "tools": tools, **limit},
        timeout=60,
    )
    response.raise_for_status()
    choice = response.json()["choices"][0]
    if choice.get("finish_reason") not in ("stop", "tool_calls"):
        raise ValueError("Incomplete chat completion")
    message = choice["message"]
    if not message.get("tool_calls") and not (message.get("content") or "").strip():
        raise ValueError("Empty chat completion")
    return message


def tool_result(call, result):
    """Match the result to the tool call that requested it."""
    return {
        "role": "tool",
        "tool_call_id": call["id"],
        "content": result if isinstance(result, str) else json.dumps(result),
    }


def support_agent_tool(conversation_id, order_id, user_id):
    conversation = Conversation.objects.filter(
        pk=conversation_id, user_id=user_id, order_id=order_id
    ).first()
    log = AgentRunLog(conversation)
    if conversation is None:
        log.conversation_missing(conversation_id)
        log.flush()
        return "Sorry, I could not find this conversation."

    log.request_received(user_id, order_id, conversation_id)
    log.using_model(settings.OPENAI_MODEL or settings.LANDING_CHAT_MODELS.split(",")[0].strip())
    history = [
        {"role": "user" if msg.role == "user" else "assistant", "content": msg.content}
        for msg in conversation.messages.order_by("created_at")
        if msg.content
    ]
    log.user_message(next((m["content"] for m in reversed(history) if m["role"] == "user"), ""))
    log.chat_context_loaded(max(len(history) - 1, 0))
    messages = [
        {
            "role": "system",
            "content": (
                f"{SUPPORT_SYSTEM_PROMPT}\n\n"
                f"This conversation is about order {order_id} and user {user_id}."
            ),
        },
        *history,
    ]

    try:
        for step in range(1, 6):
            log.asking_agent(step)
            message = chat_completion(messages, SUPPORT_TOOLS)
            calls = message.get("tool_calls")
            if not calls:
                reply = message["content"].strip()
                log.no_tool_needed(step)
                log.agent_reply(reply)
                return reply

            messages.append(message)
            log.decided_tools([call["function"]["name"] for call in calls])
            for call in calls:
                name = call["function"]["name"]
                args = json.loads(call["function"]["arguments"])
                log.calling_tool(name, args)
                if name == "escalate_to_manager":
                    result = manager_support_tool(args["case_summary"], user_id)
                else:
                    args["user_id"] = user_id
                    result = execute_tool(name, args)
                log.tool_returned(name, result)
                messages.append(tool_result(call, result))
            log.feeding_tool_results()

        log.max_steps_reached(conversation_id)
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        logger.exception("Support could not complete the chat")
    finally:
        log.flush()
    return FALLBACK_REPLY


def manager_support_tool(case_summary, user_id):
    """The manager may consult Risk once before deciding."""
    messages = [
        {"role": "system", "content": MANAGER_SYSTEM_PROMPT},
        {"role": "user", "content": case_summary},
    ]
    try:
        message = chat_completion(messages, MANAGER_TOOLS)
        calls = message.get("tool_calls")
        if not calls:
            return message["content"].strip()
        if len(calls) != 1 or calls[0]["function"]["name"] != "escalate_to_risk":
            return MANAGER_FALLBACK

        verdict = risk_support_tool(user_id)
        messages.append(message)
        messages.append(tool_result(calls[0], verdict))
        decision = chat_completion(messages, MANAGER_TOOLS)
        if decision.get("tool_calls"):
            return MANAGER_FALLBACK
        return decision["content"].strip()
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        logger.exception("Manager could not complete the review")
        return MANAGER_FALLBACK


def risk_support_tool(user_id):
    """Only accept a verdict after the model has seen this customer's profile."""
    messages = [
        {"role": "system", "content": RISK_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Call get_user_refund_risk for user {user_id} and assess risk.",
        },
    ]
    try:
        message = chat_completion(messages, RISK_TOOLS, max_tokens=2048)
        calls = message.get("tool_calls") or []
        if len(calls) != 1 or calls[0]["function"]["name"] != "get_user_refund_risk":
            return RISK_FALLBACK

        profile = get_user_refund_risk(user_id)
        messages.append(message)
        messages.append(tool_result(calls[0], profile))
        verdict = chat_completion(messages, RISK_TOOLS, max_tokens=2048)
        if verdict.get("tool_calls"):
            return RISK_FALLBACK
        return verdict["content"].strip()
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        logger.exception("Risk analyst could not complete the review")
        return RISK_FALLBACK
