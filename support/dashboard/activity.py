from datetime import date, datetime, time, timedelta

from django.utils import timezone

from orders.utils.choices import Event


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
