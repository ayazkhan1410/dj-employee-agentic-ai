import asyncio
import logging
import time

from django_eventstream import send_event

logger = logging.getLogger(__name__)


def user_channel(user_id):
    return f"agent-logs-{user_id}"


def notify_activity(user_id, conversation_id, event_type):
    try:
        send_event(
            user_channel(user_id),  # Channel for the conversation owner
            event_type,  # Event name that React listens for
            {"conversation_id": conversation_id},  # Payload identifying the chat
        )
    except Exception:
        logger.exception("Failed to send %s to user %s", event_type, user_id)


def notify_message_created(user_id, conversation_id):
    notify_activity(user_id, conversation_id, "chat_message_created")


def notify_chat_chunk(user_id, conversation_id, text, *, stream_id=None, phase="text"):
    try:
        send_event(
            user_channel(user_id),  # Channel
            "chat_message_chunk",   # Event name
            {                       # Payload
                "conversation_id": conversation_id,
                "stream_id": str(stream_id) if stream_id else None,
                "phase": phase,
                "text": text,
            },
        )
    except Exception:
        logger.exception("Failed to stream chat chunk")


async def until_expiry(stream, expires):
    # Reconnect with a fresh JWT rather than keeping an expired session open.
    try:
        async with asyncio.timeout(expires - time.time()):
            async for chunk in stream:
                yield chunk
    except TimeoutError:
        return
