from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django_eventstream import send_event
from django_eventstream.views import events
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_employee.pagination import paginate_queryset, paginate_section
from ai_employee.schema import DetailErrorSerializer
from orders.models import Order
from orders.utils.choices import Event, Role
from support.dashboard import activity
from support.models import AgentLog, Conversation, Message
from support.schema import (
    AgentLogsDashboardSerializer,
    ChatMessageSerializer,
    ConversationDetailSerializer,
    ConversationHistorySerializer,
    ConversationPageSerializer,
    OrderChatReplySerializer,
)
from support.serializers import ConversationFilters, DashboardFilters, DetailFilters
from support.utils.agent_v2 import support_agent_v2
from support.utils.notify_event import notify_message_created, until_expiry, user_channel


class AgentLogStreamAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    def perform_content_negotiation(self, request, force=False):
        # django-eventstream streams successes directly. Only DRF errors need rendering.
        return JSONRenderer(), "application/json"

    @extend_schema(exclude=True)
    def get(self, request, test_stream=False):
        # Only the server can select the channel.
        if request.query_params:
            raise ValidationError("This stream takes no query parameters.")

        channel = "test-channel" if test_stream else user_channel(request.user.pk)
        response = events(request, channels=[channel])
        if response.streaming:
            response.streaming_content = until_expiry(
                response.streaming_content, request.auth["exp"]
            )
        return response


class TestEventAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        send_event(
            "test-channel",
            "test_message",
            {
                "message": "Hello from Django SSE!",
            },
        )
        return Response({"success": True}, status=status.HTTP_200_OK)


class AgentLogsDashboardAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Support"],
        summary="Get agent activity and recorded token usage",
        description="Latest 40 matching events. Charts cover all visible conversations.",
        parameters=[DashboardFilters],
        responses={200: AgentLogsDashboardSerializer, 400: dict, 401: DetailErrorSerializer},
    )
    def get(self, request):
        params = activity.validated_filters(DashboardFilters, request)
        conversations = activity.visible_conversations(request.user)
        logs = AgentLog.objects.filter(conversation__in=conversations)

        # Filters narrow the feed only. Charts always describe all visible logs.
        day = params.get("date")
        filters = Q(**activity.date_range(day, day))
        if "event_type" in params:
            filters &= Q(event_type=params["event_type"])
        if "conversation_id" in params:
            filters &= Q(conversation_id=params["conversation_id"])
        feed = logs.filter(filters).order_by("-created_at", "-id")

        counts = logs.aggregate(
            log_count=Count("id"),
            conversation_count=Count("conversation_id", distinct=True),
            **{f"{event}_count": Count("id", filter=Q(event_type=event)) for event in Event.values},
        )
        counts["filtered_count"] = feed.count() if params else counts["log_count"]

        tools = (
            logs.filter(event_type=Event.TOOL_CALL)
            .exclude(tool_name="")
            .values_list("tool_name")
            .annotate(total=Count("id"))
            .order_by("-total", "tool_name")[:8]
        )
        busiest = (
            logs.values_list("conversation_id", "conversation__title", "conversation__order_id")
            .annotate(total=Count("id"))
            .order_by("-total", "-conversation_id")[:8]
        )
        data = activity.dashboard_data(
            counts=counts,
            daily=activity.daily_activity(logs),
            usage=activity.usage_by_agent(logs),
            tools=tools,
            conversations=busiest,
            filters=params,
            recent=activity.log_rows(feed[:40], request.user),
        )
        return Response(data)


class ConversationListAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        operation_id="support_conversations_list",
        tags=["Support"],
        summary="Search conversations and compare recorded usage",
        description="Search titles or filter by order and inclusive local creation dates.",
        parameters=[ConversationFilters],
        responses={
            200: ConversationPageSerializer,
            400: dict,
            401: DetailErrorSerializer,
            404: DetailErrorSerializer,
        },
    )
    def get(self, request):
        params = activity.validated_filters(ConversationFilters, request)
        filters = Q(**activity.date_range(params.get("date_from"), params.get("date_to")))
        if params.get("search"):
            filters &= Q(title__icontains=params["search"])
        if "order_id" in params:
            filters &= Q(order_id=params["order_id"])

        chats = activity.visible_conversations(request.user).filter(filters)
        chats = activity.sort_conversations(chats, params["ordering"])
        try:
            paginator, page = paginate_queryset(request, chats, page_size=params["page_size"])
        except NotFound as exc:
            raise NotFound({"message": "Page out of range."}) from exc
        return paginator.get_paginated_response(activity.conversation_summaries(page))


class ConversationDetailAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Support"],
        summary="Read a conversation timeline, messages and token breakdown",
        description="Agent and event filters apply to logs. Totals include all events.",
        parameters=[DetailFilters],
        responses={
            200: ConversationDetailSerializer,
            400: dict,
            401: DetailErrorSerializer,
            404: DetailErrorSerializer,
        },
    )
    def get(self, request, conversation_id):
        chat = activity.visible_conversations(request.user).filter(pk=conversation_id).first()
        if chat is None:
            raise NotFound({"message": "Conversation not found."})

        params = activity.validated_filters(DetailFilters, request)
        ordering = activity.stable_ordering(params["ordering"])
        messages = activity.chat_messages().filter(conversation=chat).order_by(*ordering)
        logs = chat.agent_logs.all()

        # Compute totals before narrowing the timeline.
        usage = activity.usage_by_agent(logs)
        summary = logs.aggregate(
            log_count=Count("id"),
            tool_call_count=Count("id", filter=Q(event_type=Event.TOOL_CALL)),
        )
        summary.update(activity.usage_totals(usage), message_count=messages.count())

        filters = Q()
        if "agent" in params:
            filters &= Q(agent_name=params["agent"])
        if "event_type" in params:
            filters &= Q(event_type=params["event_type"])
        timeline = logs.filter(filters).order_by(*ordering)

        message_page, message_meta = paginate_section(
            messages, params["message_page"], params["page_size"], summary["message_count"]
        )
        log_page, log_meta = paginate_section(
            timeline, params["log_page"], params["page_size"],
            timeline.count() if filters else summary["log_count"],
        )
        return Response({
            "conversation_id": chat.pk,
            "order_id": chat.order_id,
            "title": str(chat),
            "created_at": chat.created_at,
            "summary": summary,
            "token_usage": usage,
            "messages": list(message_page.values("id", "role", "content", "created_at")),
            "agent_logs": activity.log_rows(log_page, request.user),
            "pagination": {"messages": message_meta, "agent_logs": log_meta},
            "can_view_raw": activity.can_view_raw(request.user),
        })


class ChatSupportAPIView(APIView):
    @extend_schema(
        tags=["Support"],
        operation_id="support_general_chat_get",
        summary="Check the general chat placeholder",
        description="Returns a fixed message. Use the order-specific route to chat with the agent.",
        responses={200: ChatMessageSerializer, 401: DetailErrorSerializer},
    )
    def get(self, request, pk=None):
        return Response({
            "message": "Hello, world!"
        }, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Support"],
        operation_id="support_general_chat_send",
        summary="Send a message to the general chat placeholder",
        description="Accepts a message and returns a fixed reply without saving a conversation.",
        request=ChatMessageSerializer,
        responses={200: ChatMessageSerializer, 400: ChatMessageSerializer,
                   401: DetailErrorSerializer},
    )
    def post(self, request):
        serializer = ChatMessageSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                "message": "Message is required"
            }, status=status.HTTP_400_BAD_REQUEST)

        # TODO: Implement the logic to handle the user message

        return Response({
            "message": "Hello, world!"
        }, status=status.HTTP_200_OK)


class ChatSupportOrderDetailAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Support"],
        summary="Read an order conversation",
        description="Get the messages for one of your orders. A new conversation is empty.",
        responses={200: ConversationHistorySerializer, 401: DetailErrorSerializer,
                   404: DetailErrorSerializer},
    )
    def get(self, request, order_id):
        get_object_or_404(Order, id=order_id, user=request.user)
        conversation = (
            Conversation.objects.filter(
                order_id=order_id,
                user=request.user,
            )
            .order_by("id")
            .first()
        )
        if conversation is None:
            return Response(
                {
                    "conversation_id": None,
                    "order_id": order_id,
                    "messages": [],
                },
                status=status.HTTP_200_OK,
            )

        messages = conversation.messages.order_by("created_at", "id")
        return Response(
            {
                "conversation_id": conversation.id,
                "order_id": order_id,
                "messages": [
                    {
                        "id": message.id,
                        "role": message.role,
                        "content": message.content,
                        "created_at": message.created_at.isoformat(),
                    }
                    for message in messages
                    if message.content
                ],
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Support"],
        summary="Send a message about an order",
        description="Save your message, call the support agent, and return its saved reply.",
        request=ChatMessageSerializer,
        examples=[OpenApiExample(
            "Delivery question", value={"message": "Where is my order?"}, request_only=True,
        )],
        responses={200: OrderChatReplySerializer, 400: ChatMessageSerializer,
                   401: DetailErrorSerializer, 404: DetailErrorSerializer},
    )
    def post(self, request, order_id):
        serializer = ChatMessageSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                "message": "Message is required"
            }, status=status.HTTP_400_BAD_REQUEST)

        user_message = serializer.validated_data["message"]
        with transaction.atomic():
            order = get_object_or_404(
                Order.objects.select_for_update(),
                id=order_id,
                user=request.user,
            )

            conversation = (
                Conversation.objects.select_for_update()
                .filter(order=order, user=request.user)
                .order_by("id")
                .first()
            )
            if conversation is None:
                conversation = Conversation.objects.create(
                    order=order,
                    user=request.user,
                    title=user_message[:255],
                )

            Message.objects.create(
                conversation=conversation,
                content=user_message,
                role=Role.USER,
            )
            transaction.on_commit(
                lambda: notify_message_created(
                    request.user.id,
                    conversation.id,
                )
            )

        # Sending message to the AI V1
        # ai_response = support_agent_tool(
        #     conversation_id=conversation.pk,
        #     order_id=order.pk,
        #     user_id=request.user.pk,
        # )

        # Sending message to the AI V2
        ai_response = support_agent_v2(
            conversation_id=conversation.pk,
            order_id=order.pk,
            user_id=request.user.pk,
            stream_id=serializer.validated_data.get("stream_id"),
        )

        # Saving the AI response
        Message.objects.create(
            conversation=conversation,
            content=ai_response,
            role=Role.ASSISTANT,
        )
        transaction.on_commit(
            lambda: notify_message_created(
                request.user.id,
                conversation.id,
            )
        )

        return Response(
            {
                "message": ai_response,
                "conversation_id": conversation.pk,
                "order_id": order.pk,
            },
            status=status.HTTP_200_OK,
        )
