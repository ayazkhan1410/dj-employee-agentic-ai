from functools import partial

from django.db import transaction

from support.models import AgentLog as AgentLogRow
from support.utils.notify_event import notify_activity


class AgentLog:
    def __init__(
        self, conversation, event_type, content, input_tokens=0, output_tokens=0,
        agent_name="", tool_name="",
    ):
        self.conversation = conversation
        self.event_type = event_type
        self.content = content
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens

        # Creating Agent Log object
        self.row = AgentLogRow.objects.create(
            conversation=conversation,
            event_type=event_type,
            content=content,
            agent_name=agent_name,
            tool_name=tool_name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

        if conversation is not None:
            transaction.on_commit(
                partial(notify_activity, conversation.user_id, conversation.pk, "agent_log_created")
            )
