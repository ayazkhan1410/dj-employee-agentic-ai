from datetime import timedelta
from uuid import uuid4

from django.contrib.auth.models import Permission, User
from django.utils import timezone
from rest_framework.test import APITestCase

from orders.utils.choices import Event, Role
from support.models import AgentLog, Conversation, Message

CHATS = "/api/support/conversations/"
DASHBOARD = "/api/support/agent-logs/"


class ActivityTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="customer")
        cls.other = User.objects.create_user(username="another")
        cls.chat = Conversation.objects.create(user=cls.user, title="Parcel damaged")
        cls.detail = f"{CHATS}{cls.chat.pk}/"
        cls.foreign = Conversation.objects.create(user=cls.other, title="Private")
        for role in [Role.USER, Role.ASSISTANT]:
            Message.objects.create(conversation=cls.chat, role=role, content="Visible")
        for agent, inputs in [("manager", 200), ("support", 100)]:
            AgentLog.objects.create(
                conversation=cls.chat,
                agent_name=agent,
                event_type=Event.TOKEN_USAGE,
                input_tokens=inputs,
                output_tokens=10,
                content="Internal",
            )
        AgentLog.objects.create(
            conversation=cls.chat,
            agent_name="manager",
            event_type=Event.TOOL_CALL,
            tool_name="escalate_to_risk",
            content="Internal",
            input_tokens=1000,
        )
        AgentLog.objects.create(conversation=cls.foreign, event_type=Event.FINAL, content="Private")

    def setUp(self):
        self.client.force_authenticate(self.user)

    def test_scope_and_raw_permissions(self):
        self.assertEqual(self.client.get(f"{CHATS}{self.foreign.id}/").status_code, 404)
        self.user.is_staff = True
        for url in [DASHBOARD, CHATS, self.detail]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn(b"Internal", response.content)
            self.assertNotIn(b"Private", response.content)
        self.user.user_permissions.add(
            *Permission.objects.filter(
                content_type__app_label="support",
                codename__in=["view_agentlog", "view_message", "view_conversation"],
            )
        )
        staff = User.objects.get(pk=self.user.pk)
        staff.is_staff = True
        self.client.force_authenticate(staff)
        self.assertContains(self.client.get(self.detail), "Internal")
        self.assertContains(self.client.get(DASHBOARD), "Private")
        self.client.force_authenticate(None)
        for url in [DASHBOARD, CHATS, self.detail]:
            self.assertEqual(self.client.get(url).status_code, 401)

    def test_summary_counts_and_bounded_queries(self):
        Conversation.objects.bulk_create([Conversation(user=self.user) for _ in range(15)])
        with self.assertNumQueries(4):
            data = self.client.get(CHATS, {"ordering": "-total_tokens"}).json()
        self.assertEqual(data["count"], 16)
        self.assertEqual(len(data["results"]), 10)
        row = data["results"][0]
        self.assertEqual(row["message_count"], 2)
        self.assertEqual(row["log_count"], 3)
        self.assertEqual(row["total_tokens"], 320)
        self.assertEqual(row["api_call_count"], 2)
        self.assertEqual(row["tool_call_count"], 1)
        self.assertEqual(len(self.client.get(data["next"]).json()["results"]), 6)
        self.assertEqual(
            self.client.get(CHATS, {"ordering": "-last_message_at"}).json()["results"][0], row
        )

    def test_search_dates_and_validation(self):
        today = timezone.localdate()
        filters = {"search": "damaged", "date_from": today, "date_to": today}
        self.assertEqual(self.client.get(CHATS, filters).json()["count"], 1)
        self.assertEqual(
            self.client.get(CHATS, {"date_to": today - timedelta(days=1)}).json()["count"], 0
        )
        for params in [
            {"ordering": "user__email"},
            {"page_size": 51},
            {"date_from": "no"},
            {"date_from": today, "date_to": today - timedelta(days=1)},
        ]:
            self.assertEqual(self.client.get(CHATS, params).status_code, 400)
        self.assertEqual(self.client.get(self.detail, {"log_page": 0}).status_code, 400)
        self.assertEqual(self.client.get(DASHBOARD, {"event_type": "no"}).status_code, 400)

    def test_invalid_ids_and_pages(self):
        self.assertEqual(self.client.get(f"{CHATS}{2**64}/").status_code, 404)
        for params in [{"message_page": 2}, {"log_page": 2}, {"agent": "unknown"}]:
            self.assertEqual(self.client.get(self.detail, params).status_code, 400)

    def test_invalid_chat_message_is_rejected_before_agent_call(self):
        for url in ["/api/support/chat/", "/api/support/chat/1/"]:
            for payload in [{}, {"message": "  "}, {"message": ["invalid"]}]:
                response = self.client.post(url, payload, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json(), {"message": "Message is required"})

    def test_independent_pages_and_filters(self):
        params = {"page_size": 1, "agent": "manager", "ordering": "-created_at", "message_page": 2}
        with self.assertNumQueries(7):
            data = self.client.get(self.detail, params).json()
        self.assertEqual(data["pagination"]["agent_logs"]["count"], 2)
        self.assertEqual(data["messages"][0]["role"], "user")
        self.assertEqual(data["agent_logs"][0]["tool_name"], "escalate_to_risk")
        self.assertEqual(data["summary"]["total_tokens"], 320)
        self.assertEqual(data["summary"]["log_count"], 3)
        self.assertEqual(len(data["token_usage"]), 2)
        params.update(log_page=2)
        self.assertEqual(
            self.client.get(self.detail, params).json()["agent_logs"][0]["input_tokens"], 200
        )

    def test_dashboard_and_archived_rows(self):
        AgentLog.objects.filter(agent_name="support").update(archive_id=uuid4())
        Message.objects.filter(role=Role.USER).update(archive_id=uuid4())
        params = {"event_type": "tool_call", "date": timezone.localdate()}
        with self.assertNumQueries(7):
            data = self.client.get(DASHBOARD, params).json()
        self.assertEqual(data["summary"]["filtered_count"], 1)
        self.assertEqual(data["summary"]["total_tokens"], 210)
        self.assertEqual(data["charts"]["token_usage"][-1]["input_tokens"], 200)
        self.assertEqual(data["charts"]["tools"][0]["key"], "escalate_to_risk")
        self.assertEqual(self.client.get(CHATS).json()["results"][0]["message_count"], 1)
        Conversation.objects.filter(pk=self.chat.pk).update(archive_id=uuid4())
        self.assertEqual(self.client.get(DASHBOARD).json()["summary"]["log_count"], 0)
        self.assertEqual(self.client.get(self.detail).status_code, 404)
