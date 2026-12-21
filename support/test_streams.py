from unittest.mock import call, patch

from django.contrib.auth.models import User
from django.http import HttpResponse
from django.test import TestCase, TransactionTestCase
from rest_framework_simplejwt.tokens import AccessToken

from orders.utils.choices import Event
from support.models import Conversation
from support.utils.agent_logs_v2 import AgentLog
from support.utils.notify_event import notify_message_created

URL = "/api/events/"


class StreamTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="owner")
        self.headers = {"Authorization": f"Bearer {AccessToken.for_user(self.user)}"}

    def test_authentication_required(self):
        for path in (URL, "/api/events/test/"):
            self.assertEqual(self.client.get(path).status_code, 401)
            response = self.client.get(path, headers={"Authorization": "Bearer invalid"})
            self.assertEqual(response.status_code, 401)

    def test_cannot_select_another_channel(self):
        for key in ("channel", "es-meta"):
            response = self.client.get(URL, {key: "agent-logs-999"}, headers=self.headers)
            self.assertEqual(response.status_code, 400)

    @patch("support.views.events", return_value=HttpResponse())
    def test_both_publishers_match_owner_subscription(self, events):
        self.client.get(URL, headers=self.headers)
        owner = f"agent-logs-{self.user.pk}"
        self.assertEqual(events.call_args.kwargs["channels"], [owner])
        chat = Conversation.objects.create(user=self.user)
        with patch("support.utils.notify_event.send_event") as send:
            notify_message_created(self.user.pk, chat.pk)
            with self.captureOnCommitCallbacks(execute=True):
                AgentLog(chat, Event.FINAL, "Private reply")
                self.assertEqual(send.call_count, 1)
            self.assertEqual(
                send.call_args_list,
                [
                    call(owner, event, {"conversation_id": chat.pk})
                    for event in ("chat_message_created", "agent_log_created")
                ],
            )

    @patch("support.views.events", return_value=HttpResponse())
    def test_each_user_subscribes_only_to_their_own_channel(self, events):
        other = User.objects.create_superuser(username="other")
        for user in (self.user, other):
            headers = {"Authorization": f"Bearer {AccessToken.for_user(user)}"}
            self.client.get(URL, headers=headers)
            self.assertEqual(events.call_args.kwargs["channels"], [f"agent-logs-{user.pk}"])


class BrowserStreamTests(TransactionTestCase):
    # Closing a stream also closes the MySQL connection. Avoid a shared TestCase transaction.
    def test_browser_stream_request(self):
        headers = {"Accept": "text/event-stream"}
        denied = self.client.get(URL, headers=headers)
        self.assertEqual(denied.status_code, 401)
        self.assertIn("detail", denied.json())
        user = User.objects.create_user(username="stream-reader")
        headers["Authorization"] = f"Bearer {AccessToken.for_user(user)}"
        response = self.client.get(URL, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.streaming)
        self.assertTrue(response.is_async)
        self.assertEqual(response["Content-Type"], "text/event-stream")
        response.close()
