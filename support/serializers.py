from datetime import date

from rest_framework import serializers

from orders.utils.choices import Event

AGENTS = ("support", "manager", "risk")
MAX_ID = 2**63 - 1


class DashboardFilters(serializers.Serializer):
    conversation_id = serializers.IntegerField(min_value=1, max_value=MAX_ID, required=False)
    event_type = serializers.ChoiceField(choices=Event.choices, required=False)
    date = serializers.DateField(required=False)


class PageFilters(serializers.Serializer):
    page_size = serializers.IntegerField(min_value=1, max_value=50, default=10)


class ConversationFilters(PageFilters):
    search = serializers.CharField(max_length=100, required=False, allow_blank=True)
    order_id = serializers.IntegerField(min_value=1, max_value=MAX_ID, required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    ordering = serializers.ChoiceField(
        choices=[
            "created_at",
            "-created_at",
            "last_message_at",
            "-last_message_at",
            "order_id",
            "-order_id",
            "total_tokens",
            "-total_tokens",
        ],
        default="-created_at",
    )
    page = serializers.IntegerField(min_value=1, default=1)

    def validate(self, data):
        if data.get("date_from", date.min) > data.get("date_to", date.max):
            raise serializers.ValidationError("Start date must be on or before end date.")
        return data


class DetailFilters(PageFilters):
    event_type = serializers.ChoiceField(choices=Event.choices, required=False)
    agent = serializers.ChoiceField(choices=AGENTS, required=False)
    ordering = serializers.ChoiceField(choices=["created_at", "-created_at"], default="created_at")
    message_page = serializers.IntegerField(min_value=1, default=1)
    log_page = serializers.IntegerField(min_value=1, default=1)

    def page_bounds(self, field, count):
        page = self.validated_data[field]
        size = self.validated_data["page_size"]
        start = (page - 1) * size
        if start and start >= count:
            raise serializers.ValidationError({"detail": "Page out of range."})
        return slice(start, start + size), {"page": page, "page_size": size, "count": count}


class ChatMessageSerializer(serializers.Serializer):
    message = serializers.CharField()
    stream_id = serializers.UUIDField(required=False, write_only=True)
