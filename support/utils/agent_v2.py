import traceback
from pathlib import Path

from anthropic import Anthropic
from decouple import config

from support.models import Conversation
from support.utils.agent_tools import MANAGER_TOOLS, RISK_TOOLS, SUPPORT_TOOLS
from support.utils.execute_tool import execute_tool

client = Anthropic(
    api_key=config("ANTHROPIC_API_KEY"),
)

anthropic_haiku_model = config("CLAUDE_MODEL_HAIKU")
PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompts"


# Support System Prompt --> Benjamin job description
SUPPORT_SYSTEM_PROMPT = (
    (PROMPT_DIR / "system_prompt.md").read_text(encoding="utf-8")
)

MANAGER_SYSTEM_PROMPT = (
    (PROMPT_DIR / "manager_prompt.md").read_text(encoding="utf-8")
)

RISK_SYSTEM_PROMPT = (
    (PROMPT_DIR / "risk_prompt.md").read_text(encoding="utf-8")
)

MAX_AGENT_ROUNDS = 6  # stops a runaway tool loop from burning API calls
FALLBACK_REPLY = (
    "Sorry, I could not complete that right now. Please try again or "
    "email support@brightcart.com."
)
MANAGER_FALLBACK = "The manager could not return a decision."
RISK_FALLBACK = "The risk analyst could not return a verdict."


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
                    result = execute_tool(
                        block.name,
                        block.input,
                        user_id=user_id,
                        run_manager=manager_support_agent_v2,
                    )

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
def manager_support_agent_v2(case_summary, user_id):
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
                tools=MANAGER_TOOLS,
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
                    result = execute_tool(
                        block.name, block.input, user_id=user_id
                    )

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


def risk_support_agent_v2(user_id):
    try:
        risk_agent_messages = []

        risk_agent_messages = [{
            "role": "user",
            "content": (
                f"A refund case for user {user_id} was sent for a risk check. "
                f"Call get_user_refund_risk with user_id {user_id}. "
                "Use only that result: refund counts, how many orders have "
                "a refund, the last 90 days, and the reasons. "
                "Reply with Risk level (LOW, MEDIUM, or HIGH), the key "
                "signals, and what the manager should do. "
                "One denied refund is not fraud. Look for a pattern."
            ),
        }]

        for _ in range(MAX_AGENT_ROUNDS):
            response = client.messages.create(
                model=config("CLAUDE_MODEL_HAIKU"),
                max_tokens=2048,
                system=RISK_SYSTEM_PROMPT,
                tools=RISK_TOOLS,
                messages=risk_agent_messages,
            )

            if response.stop_reason == "max_tokens":
                # A partial verdict is unsafe to pass to the manager.
                return RISK_FALLBACK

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
                    result = execute_tool(block.name, block.input, user_id=user_id)

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(result),
                    })

            risk_agent_messages.append({
                "role": "assistant",
                "content": response.content,
            })
            risk_agent_messages.append({
                "role": "user",
                "content": tool_results,
            })
        return RISK_FALLBACK
    except Exception as e:
        traceback.print_exc()
        print("ERROR IN RISK AGENT ==========", str(e))
        return RISK_FALLBACK
