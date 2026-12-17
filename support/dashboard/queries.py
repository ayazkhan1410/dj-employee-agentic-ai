from datetime import timedelta

from django.db.models import Case, Count, F, Max, OuterRef, Q, Subquery, Sum, Value, When
from django.db.models.functions import Coalesce
from django.utils import timezone

from orders.utils.choices import Event, Role
from support.dashboard.activity import (
    can_view_raw,
    conversation_rows,
    dashboard_data,
    date_range,
    format_log,
    usage_totals,
)
from support.models import AgentLog, Conversation, Message


def visible_conversations(user):
    permissions = ("support.view_conversation", "support.view_message", "support.view_agentlog")
    if user.is_staff and user.has_perms(permissions):
        return Conversation.objects.all()
    return Conversation.objects.filter(user=user)


def usage_by_agent(logs):
    usage = (
        logs.filter(event_type=Event.TOKEN_USAGE)
        .values(agent=F("agent_name"))
        .annotate(
            api_calls=Count("id"),
            input_tokens=Sum("input_tokens"),
            output_tokens=Sum("output_tokens"),
        )
        .order_by("agent")
    )
    return [
        {
            **row,
            "agent": row["agent"] or "unknown",
            "total_tokens": row["input_tokens"] + row["output_tokens"],
        }
        for row in usage
    ]


def log_page(logs, user, bounds):
    fields = [
        "id",
        "event_type",
        "agent_name",
        "tool_name",
        "conversation_id",
        "created_at",
        "input_tokens",
        "output_tokens",
    ]
    if can_view_raw(user):
        fields.append("content")
    rows = logs.values(*fields, order_id=F("conversation__order_id"))[bounds]
    return [format_log(row) for row in rows]


def daily_activity(logs):
    today = timezone.localdate()
    days = [today - timedelta(days=i) for i in reversed(range(7))]
    # Local midnights also work on MySQL without installed timezone tables.
    boundaries = [When(**date_range(None, day), then=Value(i)) for i, day in enumerate(days)]
    usage = Q(event_type=Event.TOKEN_USAGE)
    rows = (
        logs.filter(**date_range(days[0], today))
        .values(day=Case(*boundaries))
        .annotate(
            count=Count("id"),
            input_tokens=Sum("input_tokens", filter=usage, default=0),
            output_tokens=Sum("output_tokens", filter=usage, default=0),
        )
    )
    daily = {day: {} for day in days}
    for row in rows:
        daily[days[row["day"]]] = row
    return daily


def get_dashboard(user, params):
    logs = AgentLog.objects.filter(conversation__in=visible_conversations(user))
    day = params.get("date")
    feed = logs.filter(**date_range(day, day))
    for field in ("event_type", "conversation_id"):
        if field in params:
            feed = feed.filter(**{field: params[field]})

    counts = logs.aggregate(
        log_count=Count("id"),
        conversation_count=Count("conversation_id", distinct=True),
        **{f"{key}_count": Count("id", filter=Q(event_type=key)) for key in Event.values},
    )
    counts["filtered_count"] = feed.count() if params else counts["log_count"]
    tools = (
        logs.filter(event_type=Event.TOOL_CALL)
        .exclude(tool_name="")
        .values_list("tool_name")
        .annotate(total=Count("id"))
        .order_by("-total", "tool_name")[:8]
    )
    conversations = (
        logs.values_list("conversation_id", "conversation__title", "conversation__order_id")
        .annotate(total=Count("id"))
        .order_by("-total", "-conversation_id")[:8]
    )
    recent = log_page(feed.order_by("-created_at", "-id"), user, slice(40))
    return dashboard_data(
        counts,
        daily_activity(logs),
        usage_by_agent(logs),
        tools,
        conversations,
        params,
        recent,
    )


def chat_messages():
    return Message.objects.filter(role__in=[Role.USER, Role.ASSISTANT])


def filtered_conversations(user, params):
    conversations = visible_conversations(user).filter(
        **date_range(params.get("date_from"), params.get("date_to"))
    )
    if params.get("search"):
        conversations = conversations.filter(title__icontains=params["search"])
    if "order_id" in params:
        conversations = conversations.filter(order_id=params["order_id"])

    ordering = params["ordering"]
    # Only compute a sort key across all matches when the user sorts by it.
    if ordering.lstrip("-") == "last_message_at":
        last = chat_messages().filter(conversation=OuterRef("pk")).order_by("-created_at")
        conversations = conversations.alias(last_message_at=Subquery(last.values("created_at")[:1]))
    if ordering.lstrip("-") == "total_tokens":
        totals = (
            AgentLog.objects.filter(conversation=OuterRef("pk"), event_type=Event.TOKEN_USAGE)
            .values("conversation")
            .annotate(tokens=Sum(F("input_tokens") + F("output_tokens")))
        )
        conversations = conversations.alias(
            total_tokens=Coalesce(Subquery(totals.values("tokens")), 0)
        )
    tie = "-id" if ordering.startswith("-") else "id"
    return conversations.order_by(ordering, tie)


def conversation_summaries(page):
    ids = [chat.id for chat in page]
    # Separate groups prevent each message from multiplying every log in a join.
    message_rows = (
        chat_messages()
        .filter(conversation_id__in=ids)
        .values("conversation_id")
        .annotate(
            message_count=Count("id"),
            last_message_at=Max("created_at"),
        )
    )
    usage = Q(event_type=Event.TOKEN_USAGE)
    log_rows = (
        AgentLog.objects.filter(conversation_id__in=ids)
        .values("conversation_id")
        .annotate(
            log_count=Count("id"),
            tool_call_count=Count("id", filter=Q(event_type=Event.TOOL_CALL)),
            api_call_count=Count("id", filter=usage),
            input_tokens=Sum("input_tokens", filter=usage, default=0),
            output_tokens=Sum("output_tokens", filter=usage, default=0),
        )
    )
    return conversation_rows(page, message_rows, log_rows)


def conversation_detail(chat, user, filters):
    params = filters.validated_data
    ordering = (params["ordering"], "-id" if params["ordering"].startswith("-") else "id")
    messages = chat_messages().filter(conversation=chat).order_by(*ordering)
    logs = chat.agent_logs.all()
    summary = logs.aggregate(
        log_count=Count("id"),
        tool_call_count=Count("id", filter=Q(event_type=Event.TOOL_CALL)),
    )
    usage = usage_by_agent(logs)
    summary.update(usage_totals(usage), message_count=messages.count())
    if "agent" in params:
        logs = logs.filter(agent_name=params["agent"])
    if "event_type" in params:
        logs = logs.filter(event_type=params["event_type"])
    filtered = "agent" in params or "event_type" in params
    log_slice, log_meta = filters.page_bounds(
        "log_page",
        logs.count() if filtered else summary["log_count"],
    )
    msg_slice, msg_meta = filters.page_bounds("message_page", summary["message_count"])
    return {
        "conversation_id": chat.id,
        "order_id": chat.order_id,
        "title": str(chat),
        "created_at": chat.created_at,
        "summary": summary,
        "token_usage": usage,
        "messages": list(messages.values("id", "role", "content", "created_at")[msg_slice]),
        "agent_logs": log_page(logs.order_by(*ordering), user, log_slice),
        "pagination": {"messages": msg_meta, "agent_logs": log_meta},
        "can_view_raw": can_view_raw(user),
    }
