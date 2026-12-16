from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter
from rest_framework import serializers

from ai_employee.schema import ChartCountSerializer, DailyCountSerializer
from orders.utils.choices import Event, Role


class ChatMessageSerializer(serializers.Serializer):
    message = serializers.CharField()


class ConversationMessageSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    role = serializers.ChoiceField(choices=Role.choices)
    content = serializers.CharField()
    created_at = serializers.DateTimeField()


class ConversationHistorySerializer(serializers.Serializer):
    conversation_id = serializers.IntegerField(allow_null=True)
    order_id = serializers.IntegerField()
    messages = ConversationMessageSerializer(many=True)


class OrderChatReplySerializer(ChatMessageSerializer):
    conversation_id = serializers.IntegerField()
    order_id = serializers.IntegerField()


class AgentLogSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    event_type = serializers.ChoiceField(choices=Event.choices)
    event_label = serializers.CharField()
    content = serializers.CharField(allow_blank=True)
    conversation_id = serializers.IntegerField(allow_null=True)
    order_id = serializers.IntegerField(allow_null=True)
    created_at = serializers.DateTimeField()


class AgentLogSummarySerializer(serializers.Serializer):
    log_count = serializers.IntegerField()
    support_count = serializers.IntegerField()
    tool_call_count = serializers.IntegerField()
    tool_result_count = serializers.IntegerField()
    final_count = serializers.IntegerField()
    conversation_count = serializers.IntegerField()
    filtered_count = serializers.IntegerField()


class ConversationCountSerializer(ChartCountSerializer):
    order_id = serializers.IntegerField(allow_null=True)
    conversation_id = serializers.IntegerField()


class AgentLogChartsSerializer(serializers.Serializer):
    events = ChartCountSerializer(many=True)
    volume = DailyCountSerializer(many=True)
    tools = ChartCountSerializer(many=True)
    conversations = ConversationCountSerializer(many=True)


class AgentLogFiltersSerializer(serializers.Serializer):
    event_type = serializers.CharField(allow_null=True)
    conversation_id = serializers.IntegerField(allow_null=True)
    date = serializers.CharField(allow_null=True)


class AgentLogsDashboardSerializer(serializers.Serializer):
    summary = AgentLogSummarySerializer()
    charts = AgentLogChartsSerializer()
    filters = AgentLogFiltersSerializer()
    recent_logs = AgentLogSerializer(many=True)


AGENT_LOG_PARAMETERS = [
    OpenApiParameter("event_type", str, enum=Event.values, description="Filter the event feed."),
    OpenApiParameter("conversation_id", int, description="Show events for this conversation."),
    OpenApiParameter("date", OpenApiTypes.DATE, description="Filter by local calendar date."),
]
