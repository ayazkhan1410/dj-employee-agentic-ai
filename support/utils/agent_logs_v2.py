from support.models import AgentLog as AgentLogRow


class AgentLog:
    def __init__(self, conversation, event_type, content):
        self.conversation = conversation
        self.event_type = event_type
        self.content = content

        # Creating Agent Log object
        self.row = AgentLogRow.objects.create(
            conversation=conversation,
            event_type=event_type,
            content=content,
        )
