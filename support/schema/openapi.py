from rest_framework import serializers

from ai_employee.schema import ChartCountSerializer, DailyCountSerializer
from orders.utils.choices import Event, Role
from support.serializers import ChatMessageSerializer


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


class TokensSerializer(serializers.Serializer):
    input_tokens = serializers.IntegerField()
    output_tokens = serializers.IntegerField()


class DailyUsageSerializer(TokensSerializer):
    date = serializers.DateField()


class AgentUsageSerializer(TokensSerializer):
    agent = serializers.CharField()
    api_calls = serializers.IntegerField()
    total_tokens = serializers.IntegerField()


class ChatTotalsSerializer(TokensSerializer):
    total_tokens = serializers.IntegerField()
    api_call_count = serializers.IntegerField()
    message_count = serializers.IntegerField()
    log_count = serializers.IntegerField()
    tool_call_count = serializers.IntegerField()


class ChatHeaderSerializer(serializers.Serializer):
    conversation_id = serializers.IntegerField()
    order_id = serializers.IntegerField(allow_null=True)
    title = serializers.CharField()
    created_at = serializers.DateTimeField()


class ConversationRowSerializer(ChatHeaderSerializer, ChatTotalsSerializer):
    last_message_at = serializers.DateTimeField(allow_null=True)


class ConversationPageSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = ConversationRowSerializer(many=True)


class PageInfoSerializer(serializers.Serializer):
    page = serializers.IntegerField()
    page_size = serializers.IntegerField()
    count = serializers.IntegerField()


class ChatPaginationSerializer(serializers.Serializer):
    messages = PageInfoSerializer()
    agent_logs = PageInfoSerializer()


class AgentLogSerializer(TokensSerializer):
    agent = serializers.CharField()
    tool_name = serializers.CharField(allow_blank=True)
    id = serializers.IntegerField()
    event_type = serializers.ChoiceField(choices=Event.choices)
    event_label = serializers.CharField()
    content = serializers.CharField(allow_blank=True)
    conversation_id = serializers.IntegerField(allow_null=True)
    order_id = serializers.IntegerField(allow_null=True)
    created_at = serializers.DateTimeField()


class AgentLogSummarySerializer(serializers.Serializer):
    log_count = serializers.IntegerField()
    total_input_tokens = serializers.IntegerField()
    total_output_tokens = serializers.IntegerField()
    total_tokens = serializers.IntegerField()
    total_api_calls = serializers.IntegerField()
    support_count = serializers.IntegerField()
    manager_count = serializers.IntegerField()
    risk_count = serializers.IntegerField()
    token_usage_count = serializers.IntegerField()
    tool_call_count = serializers.IntegerField()
    tool_result_count = serializers.IntegerField()
    final_count = serializers.IntegerField()
    conversation_count = serializers.IntegerField()
    filtered_count = serializers.IntegerField()


class ConversationCountSerializer(ChartCountSerializer):
    order_id = serializers.IntegerField(allow_null=True)
    conversation_id = serializers.IntegerField()


class AgentLogChartsSerializer(serializers.Serializer):
    token_usage = DailyUsageSerializer(many=True)
    agent_usage = AgentUsageSerializer(many=True)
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


class ConversationDetailSerializer(ChatHeaderSerializer):
    summary = ChatTotalsSerializer()
    messages = ConversationMessageSerializer(many=True)
    agent_logs = AgentLogSerializer(many=True)
    token_usage = AgentUsageSerializer(many=True)
    pagination = ChatPaginationSerializer()
    can_view_raw = serializers.BooleanField()
