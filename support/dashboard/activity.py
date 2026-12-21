from datetime import date, datetime, time, timedelta

from django.db.models import Case, Count, F, Max, Q, Sum, Value, When
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from orders.utils.choices import Event, Role
from support.models import AgentLog, Conversation, Message


def date_range(start, end):
    bounds = {}
    if start and start != date.min:
        bounds["created_at__gte"] = timezone.make_aware(datetime.combine(start, time.min))
    if end and end != date.max:
        bounds["created_at__lt"] = timezone.make_aware(
            datetime.combine(end + timedelta(days=1), time.min)
        )
    return bounds


def first_error(errors):
    """Turn DRF validation errors (dict, list or string) into one readable sentence."""
    if isinstance(errors, dict):
        field, detail = next(iter(errors.items()))
        message = first_error(detail)
        return message if field in ("non_field_errors", "detail") else f"{field}: {message}"
    if isinstance(errors, (list, tuple)):
        return first_error(errors[0]) if errors else "Invalid request."
    return str(errors)


def can_view_raw(user):
    return user.is_staff and user.has_perm("support.view_agentlog")


def usage_totals(rows):
    inputs = sum(row["input_tokens"] for row in rows)
    outputs = sum(row["output_tokens"] for row in rows)
    return {
        "api_call_count": sum(row["api_calls"] for row in rows),
        "input_tokens": inputs,
        "output_tokens": outputs,
        "total_tokens": inputs + outputs,
    }


def format_log(row):
    event = Event(row["event_type"])
    agent = row.pop("agent_name") or "unknown"
    tool = row["tool_name"]
    label = event.label
    if event == Event.FINAL and agent in ("manager", "risk"):
        label = "Agent reply"
    if event == Event.TOKEN_USAGE:
        description = f"{row['input_tokens']:,} input · {row['output_tokens']:,} output"
    else:
        description = tool.replace("_", " ").capitalize() or label
    return {
        **row,
        "agent": agent,
        "event_label": label,
        "content": row.get("content") or description,
    }


def dashboard_data(counts, daily, usage, tools, conversations, filters, recent):
    totals = usage_totals(usage)
    return {
        "summary": {
            **counts,
            "total_input_tokens": totals["input_tokens"],
            "total_output_tokens": totals["output_tokens"],
            "total_tokens": totals["total_tokens"],
            "total_api_calls": totals["api_call_count"],
        },
        "charts": {
            "volume": [
                {"date": day, "label": day.strftime("%a"), "value": row.get("count", 0)}
                for day, row in daily.items()
            ],
            "token_usage": [
                {
                    "date": day,
                    "input_tokens": row.get("input_tokens", 0),
                    "output_tokens": row.get("output_tokens", 0),
                }
                for day, row in daily.items()
            ],
            "agent_usage": usage,
            "tools": [{"key": name, "label": name, "value": count} for name, count in tools],
            "events": [
                {"key": key, "label": label, "value": counts[f"{key}_count"]}
                for key, label in Event.choices
            ],
            "conversations": [
                {
                    "key": str(pk),
                    "label": title or f"Chat #{pk}",
                    "value": count,
                    "order_id": order,
                    "conversation_id": pk,
                }
                for pk, title, order, count in conversations
            ],
        },
        "filters": {key: filters.get(key) for key in ("event_type", "date", "conversation_id")},
        "recent_logs": recent,
    }


def conversation_rows(page, messages, logs):
    message_map = {row["conversation_id"]: row for row in messages}
    log_map = {row["conversation_id"]: row for row in logs}
    rows = []
    for chat in page:
        row = {
            "conversation_id": chat.id,
            "order_id": chat.order_id,
            "title": str(chat),
            "created_at": chat.created_at,
            "message_count": 0,
            "last_message_at": None,
            "log_count": 0,
            "tool_call_count": 0,
            "api_call_count": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            **message_map.get(chat.id, {}),
            **log_map.get(chat.id, {}),
        }
        row["total_tokens"] = row["input_tokens"] + row["output_tokens"]
        rows.append(row)
    return rows


def validated_filters(serializer_class, request):
    serializer = serializer_class(data=request.query_params)
    if not serializer.is_valid():
        raise ValidationError({"message": first_error(serializer.errors)})
    return serializer.validated_data


def stable_ordering(field):
    # Use the id to keep equal sort values in the same order across pages.
    return field, "-id" if field.startswith("-") else "id"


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


def log_rows(logs, user):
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
    rows = logs.values(*fields, order_id=F("conversation__order_id"))
    return [format_log(row) for row in rows]


def chat_messages():
    return Message.objects.filter(role__in=[Role.USER, Role.ASSISTANT])


def daily_activity(logs):
    today = timezone.localdate()
    days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    # Use local midnight boundaries even on MySQL without timezone tables.
    # Return an index because MySQL can convert CASE date values to strings.
    boundaries = [
        When(**date_range(None, day), then=Value(index))
        for index, day in enumerate(days)
    ]
    usage = Q(event_type=Event.TOKEN_USAGE)
    rows = (
        logs.filter(**date_range(days[0], today))
        .values(day_index=Case(*boundaries))
        .annotate(
            count=Count("id"),
            input_tokens=Sum("input_tokens", filter=usage, default=0),
            output_tokens=Sum("output_tokens", filter=usage, default=0),
        )
    )
    daily = {day: {} for day in days}
    for row in rows:
        day = days[row["day_index"]]
        daily[day] = row
    return daily


def sort_conversations(chats, ordering):
    # Reverse joins bypass the active manager, so exclude archived rows explicitly.
    field = ordering.lstrip("-")
    if field == "last_message_at":
        messages = Q(
            messages__archive_id__isnull=True,
            messages__role__in=[Role.USER, Role.ASSISTANT],
        )
        chats = chats.alias(last_message_at=Max("messages__created_at", filter=messages))
    elif field == "total_tokens":
        usage = Q(agent_logs__archive_id__isnull=True, agent_logs__event_type=Event.TOKEN_USAGE)
        tokens = F("agent_logs__input_tokens") + F("agent_logs__output_tokens")
        chats = chats.alias(total_tokens=Sum(tokens, filter=usage, default=0))
    return chats.order_by(*stable_ordering(ordering))


def conversation_summaries(page):
    # Group messages and logs separately so a join cannot multiply their totals.
    ids = [chat.pk for chat in page]
    messages = (
        chat_messages()
        .filter(conversation_id__in=ids)
        .values("conversation_id")
        .annotate(message_count=Count("id"), last_message_at=Max("created_at"))
    )
    usage = Q(event_type=Event.TOKEN_USAGE)
    logs = (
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
    return conversation_rows(page, messages, logs)
