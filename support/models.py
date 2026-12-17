from django.contrib.auth.models import User
from django.db import models

from orders.models import Order, TimeStampedModel
from orders.utils.choices import Event, Role


class Conversation(TimeStampedModel):
    title = models.CharField(max_length=255, null=True, blank=True)
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="conversations"
    )
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="conversations",
        null=True, blank=True
    )

    class Meta:
        indexes = (
            models.Index(fields=["user", "created_at", "id"], name="chat_owner_time_idx"),
        )

    def __str__(self):
        return self.title or f"Conversation #{self.pk}"


class Message(TimeStampedModel):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=255, choices=Role.choices)
    content = models.TextField()

    class Meta:
        indexes = (
            models.Index(fields=["conversation", "created_at", "id"], name="msg_owner_time_idx"),
        )

    def __str__(self):
        return f"{self.get_role_display().title()} message #{self.pk}"


class AgentLog(TimeStampedModel):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="agent_logs",
        null=True, blank=True
    )
    agent_name = models.CharField(max_length=16, blank=True)
    tool_name = models.CharField(max_length=128, blank=True)
    event_type = models.CharField(max_length=255, choices=Event.choices)
    content = models.TextField(null=True, blank=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)

    class Meta:
        indexes = (
            models.Index(fields=["conversation", "created_at", "id"], name="log_owner_time_idx"),
        )

    def __str__(self):
        return f"{self.get_event_type_display()} #{self.pk}"
