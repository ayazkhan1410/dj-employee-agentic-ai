import json
from contextlib import nullcontext
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch
from unittest.mock import call as mock_call

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone

from orders.models import Order, RefundRequest
from orders.utils.choices import Event, RefundStatus
from support.legacy import agent
from support.models import AgentLog as AgentLogRow
from support.models import Conversation, Message
from support.utils import agent_v2
from support.utils.tools import get_order_details, get_user_refund_risk


def claude_response(stop_reason, content, input_tokens, output_tokens):
    return SimpleNamespace(
        stop_reason=stop_reason,
        content=content,
        usage=SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens),
    )


def claude_stream(response):
    return nullcontext(SimpleNamespace(
        text_stream=(block.text for block in response.content if block.type == "text"),
        get_final_message=lambda: response,
    ))


class RiskAgentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = User.objects.create_user(pk=7, username="test-customer")
        cls.conversation = Conversation.objects.create(pk=1, user=user)

    def usage(self):
        return list(
            self.conversation.agent_logs.filter(event_type=Event.TOKEN_USAGE)
            .order_by("pk")
            .values_list("content", "input_tokens", "output_tokens")
        )

    def test_support_calls_manager_directly_with_authenticated_user(self):
        call = SimpleNamespace(
            type="tool_use",
            name="escalate_to_manager",
            id="m",
            input={"case_summary": "Damaged parcel", "user_id": 999},
        )
        history = SimpleNamespace(type="tool_use", name="get_refund_history", id="h", input={})
        intro = SimpleNamespace(type="text", text="Checking")
        turns = [
            claude_response("tool_use", [intro, history, call], 120, 20),
            claude_response("end_turn", [SimpleNamespace(type="text", text="OK")], 230, 7),
        ]
        with (
            patch.object(agent_v2.client.messages, "stream", side_effect=map(claude_stream, turns)),
            patch.object(agent_v2, "notify_chat_chunk") as chunk,
            patch.object(agent_v2, "manager_support_agent_v2", return_value="Approve") as manager,
        ):
            self.assertEqual(agent_v2.support_agent_v2(1, 2, 7, stream_id="chat"), "OK")
        self.assertEqual(chunk.call_args_list, [
            mock_call(7, 1, "Checking", stream_id="chat"),
            mock_call(7, 1, "", stream_id="chat", phase="tool"),
            mock_call(7, 1, "OK", stream_id="chat"),
        ])
        manager.assert_called_once_with("Damaged parcel", 7, 1)
        self.assertEqual(
            self.usage(),
            [
                ("Support agent token usage", 120, 20),
                ("Support agent token usage", 230, 7),
            ],
        )
        other_logs = self.conversation.agent_logs.exclude(event_type=Event.TOKEN_USAGE)
        self.assertEqual(other_logs.filter(input_tokens=0, output_tokens=0).count(), 5)
        calls = other_logs.filter(event_type=Event.TOOL_CALL).order_by("id")
        self.assertEqual(
            list(calls.values_list("agent_name", "tool_name")),
            [("support", "get_refund_history"), ("support", "escalate_to_manager")],
        )

    def test_manager_calls_risk_directly_with_authenticated_user(self):
        call = SimpleNamespace(
            type="tool_use", name="escalate_to_risk", id="r", input={"user_id": 99}
        )
        decision = SimpleNamespace(type="text", text="Decision: Approve refund")
        turns = [
            claude_response("tool_use", [call], 105, 12),
            claude_response("end_turn", [decision], 177, 19),
        ]
        with (
            patch.object(agent_v2.client.messages, "create", side_effect=turns) as create,
            patch.object(agent_v2, "risk_support_agent_v2", return_value="Risk level: LOW") as risk,
        ):
            result = agent_v2.manager_support_agent_v2(
                "Check the claims",
                user_id=7,
                conversation_id=1,
            )

        risk.assert_called_once_with(7, 1)
        self.assertEqual(result, decision.text)
        self.assertEqual(
            self.usage(),
            [
                ("Manager agent token usage", 105, 12),
                ("Manager agent token usage", 177, 19),
            ],
        )
        self.assertEqual(
            create.call_args.kwargs["messages"][-1]["content"],
            [{"type": "tool_result", "tool_use_id": "r", "content": "Risk level: LOW"}],
        )

    def test_truncated_verdict_is_discarded_without_retry(self):
        response = claude_response(
            "max_tokens", [SimpleNamespace(type="text", text="Risk level: HIGH")], 409, 2048
        )
        with (
            patch.object(agent_v2.client.messages, "create", return_value=response) as create,
            patch.object(agent_v2.traceback, "print_exc") as log_exception,
        ):
            self.assertEqual(
                agent_v2.risk_support_agent_v2(7, 1),
                agent_v2.RISK_FALLBACK,
            )

        self.assertEqual(self.usage(), [("Risk agent token usage", 409, 2048)])
        create.assert_called_once()
        self.assertEqual(create.call_args.kwargs["max_tokens"], 2048)
        log_exception.assert_not_called()


class RefundRiskProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="customer")

    def test_empty_profile_includes_order_count_and_zero_metrics(self):
        expected = {
            "user_id": self.user.pk,
            "user_total_orders_count": 0,
            "total_refund_requests": 0,
            "orders_with_refunds": 0,
            "refund_order_rate_pct": 0,
            "refunds_last_90_days": 0,
            "denied_refunds_count": 0,
            "approved_refunds_count": 0,
            "pending_refunds_count": 0,
            "refund_reasons": [],
        }
        self.assertEqual(get_user_refund_risk(self.user.pk), expected)

        Order.objects.create(user=self.user, total_amount=49)
        expected["user_total_orders_count"] = 1
        self.assertEqual(get_user_refund_risk(self.user.pk), expected)

    def test_counts_requests_separately_from_distinct_orders(self):
        first, second, _ = [Order.objects.create(user=self.user, total_amount=49) for _ in range(3)]
        other = User.objects.create_user(username="other")
        other_order = Order.objects.create(user=other, total_amount=49)
        RefundRequest.objects.create(order=other_order, reason="Unrelated")
        old = RefundRequest.objects.create(order=first, status=RefundStatus.REJECTED, reason="")
        RefundRequest.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(days=91)
        )
        RefundRequest.objects.create(order=first, status=RefundStatus.APPROVED, reason="Broken")
        RefundRequest.objects.create(order=second, status=RefundStatus.PENDING)

        self.assertEqual(
            get_user_refund_risk(self.user.pk),
            {
                "user_id": self.user.pk,
                "user_total_orders_count": 3,
                "total_refund_requests": 3,
                "orders_with_refunds": 2,
                "refund_order_rate_pct": 66.67,
                "refunds_last_90_days": 2,
                "denied_refunds_count": 1,
                "approved_refunds_count": 1,
                "pending_refunds_count": 1,
                "refund_reasons": ["Broken"],
            },
        )


def completion(text=None, *, tool=None, args=None, finish=None):
    message = {"role": "assistant", "content": text}
    if tool:
        message["tool_calls"] = [
            {
                "id": f"call_{tool}",
                "type": "function",
                "function": {"name": tool, "arguments": json.dumps(args or {})},
            }
        ]
    response = Mock()
    response.json.return_value = {
        "choices": [
            {
                "message": message,
                "finish_reason": finish or ("tool_calls" if tool else "stop"),
            }
        ]
    }
    return response


@override_settings(OPENAI_MODEL="test-model", OPENAI_API_KEY="offline-key")
class ChatCompletionTests(TestCase):
    def test_support_manager_risk_round_trip(self):
        user = User.objects.create_user(username="test-customer")
        order = Order.objects.create(user=user, total_amount=49)
        conversation = Conversation.objects.create(user=user, order=order)
        Message.objects.create(conversation=conversation, role="user", content="Refund please")
        RefundRequest.objects.create(order=order, reason="Broken")
        turns = [
            completion(tool="get_order_details", args={"order_id": order.pk}),
            completion(tool="get_refund_history", args={"user_id": 999}),
            completion(tool="escalate_to_manager", args={"case_summary": "Damaged order"}),
            completion(tool="escalate_to_risk"),
            completion(tool="get_user_refund_risk", args={"user_id": 999}),
            completion("Risk level: LOW"),
            completion("Decision: Approve refund"),
            completion("Your refund was approved."),
        ]
        with patch.object(agent.requests, "post", side_effect=turns) as post:
            reply = agent.support_agent_tool(conversation.pk, order.pk, user.pk)
        self.assertEqual(reply, "Your refund was approved.")
        self.assertEqual(post.call_count, 8)
        self.assertEqual(post.call_args.args[0], "https://api.openai.com/v1/chat/completions")
        payloads = [call.kwargs["json"] for call in post.call_args_list]
        self.assertEqual(payloads[3]["tools"], agent.MANAGER_TOOLS)
        self.assertEqual(payloads[4]["tools"], agent.RISK_TOOLS)
        self.assertEqual(payloads[5]["max_completion_tokens"], 2048)
        profile = payloads[5]["messages"][-1]
        self.assertEqual(profile["tool_call_id"], "call_get_user_refund_risk")
        self.assertEqual(json.loads(profile["content"])["user_id"], user.pk)
        self.assertEqual(payloads[6]["messages"][-1]["content"], "Risk level: LOW")
        self.assertEqual(payloads[7]["messages"][-1]["content"], "Decision: Approve refund")
        history = next(
            msg
            for msg in payloads[7]["messages"]
            if msg.get("tool_call_id") == "call_get_refund_history"
        )
        self.assertEqual(json.loads(history["content"])["total_refund_requests"], 1)

    @override_settings(
        OPENAI_MODEL="",
        LANDING_CHAT_SUPPORT_API_KEY="offline-router",
        LANDING_CHAT_MODELS="mock/free",
        OPENROUTER_BASE_URL="https://router.invalid",
    )
    def test_openrouter_rejects_truncated_verdict_without_retry(self):
        turns = [
            completion(tool="get_user_refund_risk", args={"user_id": 7}),
            completion("Risk level: HI", finish="length"),
        ]
        with (
            patch.object(agent.requests, "post", side_effect=turns) as post,
            self.assertLogs("support.agent", level="ERROR"),
        ):
            self.assertEqual(agent.risk_support_tool(7), agent.RISK_FALLBACK)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args.args[0], "https://router.invalid/chat/completions")
        self.assertEqual(post.call_args.kwargs["json"]["max_tokens"], 2048)


class EarlierDecisionTests(TestCase):
    """Past tool calls are not replayed to Claude, so earlier decisions must be passed explicitly."""

    @classmethod
    def setUpTestData(cls):
        user = User.objects.create_user(pk=7, username="decision-customer")
        cls.conversation = Conversation.objects.create(pk=1, user=user)
        Message.objects.create(conversation=cls.conversation, role="user", content="how to get refund")
        for result in (
            "Decision: Deny refund\nReason: Repeated pattern of similar claims.",
            "The manager could not return a decision.",
        ):
            AgentLogRow.objects.create(
                conversation=cls.conversation, event_type=Event.TOOL_RESULT, agent_name="support",
                tool_name="escalate_to_manager", content=f"escalate_to_manager finished. Result: {result}",
            )

    def test_support_prompt_lists_earlier_manager_decisions(self):
        reply = claude_response("end_turn", [SimpleNamespace(type="text", text="Denied")], 10, 5)
        with (
            patch.object(
                agent_v2.client.messages, "stream", return_value=claude_stream(reply)
            ) as stream,
            patch.object(agent_v2, "notify_chat_chunk"),
        ):
            agent_v2.support_agent_v2(1, 2, 7)
        system = stream.call_args.kwargs["system"]
        self.assertIn("Decision: Deny refund", system)
        self.assertNotIn("could not return a decision", system)

    def test_manager_has_room_to_finish_its_decision(self):
        reply = claude_response("end_turn", [SimpleNamespace(type="text", text="Decision: Deny refund")], 10, 5)
        with patch.object(agent_v2.client.messages, "create", return_value=reply) as create:
            agent_v2.manager_support_agent_v2("case", 7, 1)
        self.assertEqual(create.call_args.kwargs["max_tokens"], agent_v2.MANAGER_MAX_TOKENS)
        self.assertGreaterEqual(agent_v2.MANAGER_MAX_TOKENS, 2048)


class DeliveryDateTests(TestCase):
    def test_delivery_date_is_set_once_and_reported_to_the_agent(self):
        user = User.objects.create_user(username="delivery-customer")
        order = Order.objects.create(user=user, total_amount=10, status="shipped")
        self.assertIsNone(get_order_details(order.pk)["days_since_delivery"])

        order.status = "delivered"
        order.save()
        self.assertEqual(get_order_details(order.pk)["days_since_delivery"], 0)

        first = order.delivered_at = timezone.now() - timedelta(days=9)
        for status in ("pending", "delivered"):
            order.status = status
            order.save()
        order.refresh_from_db()
        self.assertEqual(order.delivered_at, first)
        self.assertEqual(get_order_details(order.pk)["days_since_delivery"], 9)
