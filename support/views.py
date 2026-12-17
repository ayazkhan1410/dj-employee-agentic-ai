from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_employee.schema import DetailErrorSerializer
from orders.models import Order
from orders.utils.choices import Role

# from support.agent import support_agent_tool
from support.dashboard import build_agent_logs_dashboard
from support.models import Conversation, Message
from support.schema import (
    AGENT_LOG_PARAMETERS,
    AgentLogsDashboardSerializer,
    ChatMessageSerializer,
    ConversationHistorySerializer,
    OrderChatReplySerializer,
)
from support.utils.agent_v2 import support_agent_v2


class AgentLogsDashboardAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Support"],
        summary="Get the agent activity dashboard",
        description="Get activity counts, charts, and up to 40 recent events from your chats.",
        parameters=AGENT_LOG_PARAMETERS,
        responses={200: AgentLogsDashboardSerializer, 401: DetailErrorSerializer},
    )
    def get(self, request):
        data = build_agent_logs_dashboard(
            request.user,
            request.query_params,
        )
        return Response(data)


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
        user_message = request.data.get("message")
        if not user_message:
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
        user_message = request.data.get("message")
        if not user_message:
            return Response({
                "message": "Message is required"
            }, status=status.HTTP_400_BAD_REQUEST)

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
        )

        # Saving the AI response
        Message.objects.create(
            conversation=conversation,
            content=ai_response,
            role=Role.ASSISTANT,
        )

        return Response(
            {
                "message": ai_response,
                "conversation_id": conversation.pk,
                "order_id": order.pk,
            },
            status=status.HTTP_200_OK,
        )
