import asyncio
import logging
import time
import traceback

from django.db import transaction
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

from ai_employee.pagination import StandardResultsSetPagination
from ai_employee.schema import DetailErrorSerializer
from orders.models import Order
from orders.utils.choices import Role
from support.dashboard.activity import first_error
from support.dashboard.queries import (
    conversation_detail,
    conversation_summaries,
    filtered_conversations,
    get_dashboard,
    visible_conversations,
)
from support.models import Conversation, Message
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
from support.utils.notify_event import notify_message_created, user_channel

logger = logging.getLogger(__name__)


async def until_expiry(stream, expires):
    # Reconnect with a fresh JWT rather than keeping an expired session open.
    try:
        async with asyncio.timeout(expires - time.time()):
            async for chunk in stream:
                yield chunk
    except TimeoutError:
        return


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
        """
        Return the activity dashboard for the conversations the user can see.
        """
        try:
            # ========================
            # Validate filters
            # ========================
            filters = DashboardFilters(data=request.query_params)
            if not filters.is_valid():
                return Response(
                    {"message": first_error(filters.errors)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # ========================
            # Build dashboard
            # ========================
            dashboard = get_dashboard(request.user, filters.validated_data)

            return Response(dashboard, status=status.HTTP_200_OK)

        except Exception as e:
            traceback.print_exc()
            logger.error("ERROR WHILE RETRIEVING AGENT LOGS DASHBOARD ==== %s", str(e))
            return Response(
                {"message": "Something went wrong while retrieving agent activity."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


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
        """
        Return a paginated list of conversations with message, log and token totals.
        """
        try:
            # ========================
            # Validate filters
            # ========================
            filters = ConversationFilters(data=request.query_params)
            if not filters.is_valid():
                return Response(
                    {"message": first_error(filters.errors)},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            params = filters.validated_data

            # ========================
            # Base queryset, search and sorting
            # ========================
            conversations = filtered_conversations(request.user, params)

            # ========================
            # Pagination
            # ========================
            paginator = StandardResultsSetPagination()
            paginator.page_size = params["page_size"]
            try:
                page = paginator.paginate_queryset(conversations, request)
            except NotFound:
                return Response(
                    {"message": "Page out of range."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # ========================
            # Message, log and token totals for this page
            # ========================
            summaries = conversation_summaries(page)

            return paginator.get_paginated_response(summaries)

        except Exception as e:
            traceback.print_exc()
            logger.error("ERROR WHILE RETRIEVING CONVERSATIONS ==== %s", str(e))
            return Response(
                {"message": "Something went wrong while retrieving conversations."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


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
        """
        Return one conversation with its messages, agent logs and token breakdown.
        """
        try:
            # ========================
            # Find the conversation
            # ========================
            conversation = visible_conversations(request.user).filter(pk=conversation_id).first()
            if conversation is None:
                return Response(
                    {"message": "Conversation not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # ========================
            # Validate filters
            # ========================
            filters = DetailFilters(data=request.query_params)
            if not filters.is_valid():
                return Response(
                    {"message": first_error(filters.errors)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # ========================
            # Build timeline, messages and token breakdown
            # ========================
            try:
                detail = conversation_detail(conversation, request.user, filters)
            except ValidationError as e:
                return Response(
                    {"message": first_error(e.detail)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            return Response(detail, status=status.HTTP_200_OK)

        except Exception as e:
            traceback.print_exc()
            logger.error("ERROR WHILE RETRIEVING CONVERSATION DETAIL ==== %s", str(e))
            return Response(
                {"message": "Something went wrong while retrieving the conversation."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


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
