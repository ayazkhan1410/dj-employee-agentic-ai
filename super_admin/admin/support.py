from django.contrib import admin
from django.db.models import Count, Max, Q
from django.utils import timezone

from super_admin.display import RecordAdmin, badge, preview
from support.models import AgentLog, Conversation, Message


@admin.register(Conversation)
class ConversationAdmin(RecordAdmin):
    list_display = ("subject", "customer", "order_number", "message_count", "latest")
    list_select_related = ("user",)
    list_filter = ("created_at",)
    search_fields = (
        "=id",
        "title",
        "=order__id",
        "=user__id",
        "user__email",
        "user__username",
        "user__first_name",
        "user__last_name",
    )
    search_help_text = "Search by title, order or customer"
    fields = ("title", "user", "order", "created_at", "updated_at")
    raw_id_fields = ("user", "order")

    def can_read_messages(self, request):
        return self.admin_site.get_model_admin(Message).has_view_or_change_permission(request)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if self.can_read_messages(request):
            active = Q(messages__archive_id__isnull=True)
            return qs.annotate(
                total_messages=Count("messages", filter=active),
                last_message=Max("messages__created_at", filter=active),
            )
        return qs

    def available_columns(self, request):
        if self.can_read_messages(request):
            return self.list_display
        return ("subject", "customer", "order_number", "created")

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        if obj and self.can_read_messages(request):
            message_admin = self.admin_site.get_model_admin(Message)
            messages = message_admin.get_queryset(request).filter(conversation=obj)
            context["transcript"] = reversed(list(messages.order_by("-created_at", "-pk")[:50]))
        return super().render_change_form(request, context, add, change, form_url, obj)

    @admin.display(description="Conversation", ordering="title")
    def subject(self, obj):
        return preview(obj.title or f"Conversation #{obj.pk}", 80)

    @admin.display(description="Messages", ordering="total_messages")
    def message_count(self, obj):
        return obj.total_messages

    @admin.display(description="Last message", ordering="last_message")
    def latest(self, obj):
        if obj.last_message:
            return timezone.localtime(obj.last_message).strftime("%b %d, %Y · %H:%M")
        return "—"


class ChatRecordAdmin(RecordAdmin):
    raw_id_fields = ("conversation",)
    list_select_related = ("conversation",)
    search_fields = (
        "content",
        "=conversation__id",
        "conversation__title",
        "=conversation__order__id",
    )

    @admin.display(description="Conversation", ordering="conversation_id")
    def thread(self, obj):
        return preview(str(obj.conversation), 48) if obj.conversation_id else "—"

    @admin.display(description="Content")
    def excerpt(self, obj):
        return preview(obj.content, 125)

    @admin.display(description="Created", ordering="created_at")
    def timestamp(self, obj):
        return timezone.localtime(obj.created_at).strftime("%b %d, %Y · %H:%M")


@admin.register(Message)
class MessageAdmin(ChatRecordAdmin):
    list_display = ("id", "sender", "excerpt", "thread", "timestamp")
    list_display_links = ("id", "excerpt")
    list_filter = ("role", "created_at")
    fields = ("conversation", "role", "content", "created_at", "updated_at")
    search_help_text = "Search messages, conversations or order IDs"

    @admin.display(description="Sender", ordering="role")
    def sender(self, obj):
        return badge(obj.role, obj.get_role_display().title())


@admin.register(AgentLog)
class AgentLogAdmin(ChatRecordAdmin):
    list_display = ("id", "event", "excerpt", "thread", "timestamp")
    list_display_links = ("id", "excerpt")
    list_filter = ("event_type", "created_at")
    fields = ("conversation", "event_type", "content", "created_at", "updated_at")

    @admin.display(description="Event", ordering="event_type")
    def event(self, obj):
        return badge(obj.event_type, obj.get_event_type_display())
