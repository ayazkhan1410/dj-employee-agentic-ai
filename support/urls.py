from django.urls import path

from support.views import (
    AgentLogsDashboardAPIView,
    ChatSupportAPIView,
    ChatSupportOrderDetailAPIView,
    ConversationDetailAPIView,
    ConversationListAPIView,
    TestEventAPIView,
)

urlpatterns = [
    path("test-event/", TestEventAPIView.as_view(), name="test-event"),
    path("conversations/", ConversationListAPIView.as_view(), name="support-conversations"),
    path("conversations/<int:conversation_id>/", ConversationDetailAPIView.as_view(),
         name="support-conversation-detail"),
    path(
        "agent-logs/",
        AgentLogsDashboardAPIView.as_view(),
        name="agent-logs-dashboard",
    ),
    path(
        "chat/", ChatSupportAPIView.as_view(),
        name="chat-support-api"
    ),
    path(
        "chat/<int:order_id>/",
        ChatSupportOrderDetailAPIView.as_view(),
        name="chat-support-api-order-detail",
    ),
]
