from support.models import AgentLog as AgentLogRow


class AgentLog:
    def __init__(self, conversation, event_type, content, input_tokens=0, output_tokens=0):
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
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )
