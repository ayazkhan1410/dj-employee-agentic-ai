import traceback
from pathlib import Path

from anthropic import Anthropic
from decouple import config

from orders.utils.choices import Event
from support.models import Conversation
from support.utils.agent_logs_v2 import AgentLog
from support.utils.agent_tools import MANAGER_TOOLS, RISK_TOOLS, SUPPORT_TOOLS
from support.utils.execute_tool import execute_tool
from support.utils.notify_event import notify_chat_chunk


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
# The manager's hidden reasoning counts toward this; 1024 cut off a real decision.
MANAGER_MAX_TOKENS = 2048


# agent loop --> while loop that loops until task is done
def support_agent_v2(conversation_id, order_id, user_id, stream_id=None):
    conversation = None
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
        # Past tool calls are not replayed to Claude, so without this it sees its earlier
        # "the team denied" replies as unsupported claims and "corrects" them.
        decisions = []
        for content in conversation.agent_logs.filter(
            event_type=Event.TOOL_RESULT,
            agent_name="support",
            tool_name="escalate_to_manager",
        ).order_by("created_at", "id").values_list("content", flat=True):
            decision = (content or "").split("Result: ", 1)[-1].strip()
            if decision.startswith("Decision:"):
                decisions.append(decision)
        if decisions:
            system += "\n\nEarlier manager decisions in this chat, oldest first:\n" + "\n".join(
                f"{number}. {decision}" for number, decision in enumerate(decisions, 1)
            )

        for _ in range(MAX_AGENT_ROUNDS):
            with client.messages.stream(
                model=config("CLAUDE_MODEL_HAIKU"),
                max_tokens=1024,
                system=system,
                tools=SUPPORT_TOOLS,
                messages=conversation_messages,
            ) as stream:
                for chunk in stream.text_stream:
                    notify_chat_chunk(user_id, conversation_id, chunk, stream_id=stream_id)

                response = stream.get_final_message()

            input_tokens = response.usage.input_tokens
            output_tokens = response.usage.output_tokens

            # One Claude response can contain several tool calls. Count its tokens once.
            AgentLog(
                conversation=conversation,
                event_type=Event.TOKEN_USAGE,
                agent_name="support",
                content="Support agent token usage",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )

            if response.stop_reason == "end_turn":
                reply = "\n".join(
                    block.text
                    for block in response.content
                    if block.type == "text"
                )
                reply_words = reply.split()
                reply_preview = " ".join(reply_words[:200])
                if len(reply_words) > 200:
                    reply_preview += "..."
                AgentLog(
                    conversation=conversation,
                    event_type=Event.FINAL,
                    agent_name="support",
                    content=(
                        "Support agent replied with no tool call. "
                        f"Reply: {reply_preview}"
                    ),
                )
                return reply

            if response.stop_reason != "tool_use":
                raise RuntimeError(
                    f"Unexpected stop reason: {response.stop_reason}"
                )

            # Discard the draft from this round before the next answer starts.
            notify_chat_chunk(user_id, conversation_id, "", stream_id=stream_id, phase="tool")
            tool_results = []

            for block in response.content:
                if block.type == "tool_use":
                    # Use the signed-in customer's ID even if Claude omits it or supplies another.
                    block.input["user_id"] = user_id
                    block.input["conversation_id"] = conversation.pk

                    # Before tool calling log
                    AgentLog(
                        conversation=conversation,
                        event_type=Event.TOOL_CALL,
                        agent_name="support",
                        tool_name=block.name,
                        content=(
                            f"Support agent is calling {block.name} "
                            f"with {block.input}."
                        ),
                    )
                    result = execute_tool(block.name, block.input)
                    result_words = str(result).split()
                    result_preview = " ".join(result_words[:200])
                    if len(result_words) > 200:
                        result_preview += "..."

                    # After tool calling log
                    AgentLog(
                        conversation=conversation,
                        event_type=Event.TOOL_RESULT,
                        agent_name="support",
                        tool_name=block.name,
                        content=(
                            f"{block.name} finished. "
                            f"Result: {result_preview}"
                        ),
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
        error_words = str(e).split()
        error_preview = " ".join(error_words[:200])
        if len(error_words) > 200:
            error_preview += "..."
        AgentLog(
            conversation=conversation,
            event_type=Event.SUPPORT,
            agent_name="support",
            content=(
                f"Support agent failed for order {order_id}, "
                f"user {user_id}. Error: {error_preview}"
            ),
        )
        # Never show raw errors to the customer
        return FALLBACK_REPLY


# manager loop --> while loop that loops until task is done
def manager_support_agent_v2(case_summary, user_id, conversation_id):
    conversation = None
    try:
        conversation = Conversation.objects.get(id=conversation_id)
        manager_messages = []

        manager_messages = [{
            "role": "user",
            "content": case_summary
        }]

        for _ in range(MAX_AGENT_ROUNDS):
            response = client.messages.create(
                model=config("CLAUDE_MODEL_HAIKU"),
                max_tokens=MANAGER_MAX_TOKENS,
                system=MANAGER_SYSTEM_PROMPT,
                tools=MANAGER_TOOLS,
                messages=manager_messages,
            )

            AgentLog(
                conversation=conversation,
                event_type=Event.TOKEN_USAGE,
                agent_name="manager",
                content="Manager agent token usage",
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
            )

            if response.stop_reason == "end_turn":
                reply = "\n".join(
                    block.text
                    for block in response.content
                    if block.type == "text"
                )
                reply_words = reply.split()
                reply_preview = " ".join(reply_words[:200])
                if len(reply_words) > 200:
                    reply_preview += "..."
                AgentLog(
                    conversation=conversation,
                    event_type=Event.FINAL,
                    agent_name="manager",
                    content=(
                        "Manager agent replied with no tool call. "
                        f"Reply: {reply_preview}"
                    ),
                )
                return reply

            if response.stop_reason != "tool_use":
                raise RuntimeError(
                    f"Unexpected stop reason: {response.stop_reason}"
                )

            tool_results = []

            for block in response.content:
                if block.type == "tool_use":
                    block.input["user_id"] = user_id
                    block.input["conversation_id"] = conversation.pk
                    AgentLog(
                        conversation=conversation,
                        event_type=Event.TOOL_CALL,
                        agent_name="manager",
                        tool_name=block.name,
                        content=(
                            f"Manager agent is calling {block.name} "
                            f"for user {user_id} with {block.input}."
                        ),
                    )
                    result = execute_tool(block.name, block.input)
                    result_words = str(result).split()
                    result_preview = " ".join(result_words[:200])
                    if len(result_words) > 200:
                        result_preview += "..."
                    AgentLog(
                        conversation=conversation,
                        event_type=Event.TOOL_RESULT,
                        agent_name="manager",
                        tool_name=block.name,
                        content=(
                            f"{block.name} finished for the manager. "
                            f"Result: {result_preview}"
                        ),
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
        error_words = str(e).split()
        error_preview = " ".join(error_words[:200])
        if len(error_words) > 200:
            error_preview += "..."
        AgentLog(
            conversation=conversation,
            event_type=Event.MANAGER,
            agent_name="manager",
            content=(
                f"Manager agent failed for user {user_id}. "
                f"Error: {error_preview}"
            ),
        )
        return MANAGER_FALLBACK


def risk_support_agent_v2(user_id, conversation_id):
    conversation = None

    try:
        risk_agent_messages = []
        conversation = Conversation.objects.get(id=conversation_id)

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

            AgentLog(
                conversation=conversation,
                event_type=Event.TOKEN_USAGE,
                agent_name="risk",
                content="Risk agent token usage",
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
            )

            if response.stop_reason == "max_tokens":
                # A partial verdict is unsafe to pass to the manager.
                return RISK_FALLBACK

            if response.stop_reason == "end_turn":
                reply = "\n".join(
                    block.text
                    for block in response.content
                    if block.type == "text"
                )
                reply_words = reply.split()
                reply_preview = " ".join(reply_words[:200])
                if len(reply_words) > 200:
                    reply_preview += "..."
                AgentLog(
                    conversation=conversation,
                    event_type=Event.FINAL,
                    agent_name="risk",
                    content=(
                        "Risk agent replied with no tool call. "
                        f"Reply: {reply_preview}"
                    ),
                )
                return reply

            if response.stop_reason != "tool_use":
                raise RuntimeError(
                    f"Unexpected stop reason: {response.stop_reason}"
                )

            tool_results = []

            for block in response.content:
                if block.type == "tool_use":
                    block.input["user_id"] = user_id
                    AgentLog(
                        conversation=conversation,
                        event_type=Event.TOOL_CALL,
                        agent_name="risk",
                        tool_name=block.name,
                        content=(
                            f"Risk agent is calling {block.name} "
                            f"for user {user_id} with {block.input}."
                        ),
                    )
                    result = execute_tool(block.name, block.input)
                    result_words = str(result).split()
                    result_preview = " ".join(result_words[:200])
                    if len(result_words) > 200:
                        result_preview += "..."
                    AgentLog(
                        conversation=conversation,
                        event_type=Event.TOOL_RESULT,
                        agent_name="risk",
                        tool_name=block.name,
                        content=(
                            f"{block.name} finished for the risk agent. "
                            f"Result: {result_preview}"
                        ),
                    )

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
        error_words = str(e).split()
        error_preview = " ".join(error_words[:200])
        if len(error_words) > 200:
            error_preview += "..."
        AgentLog(
            conversation=conversation,
            event_type=Event.RISK,
            agent_name="risk",
            content=(
                f"Risk agent failed for user {user_id}. "
                f"Error: {error_preview}"
            ),
        )
        return RISK_FALLBACK
