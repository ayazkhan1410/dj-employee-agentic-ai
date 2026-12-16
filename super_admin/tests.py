from pathlib import Path

from django.contrib.auth.models import Permission, User
from django.contrib.staticfiles import finders
from django.template.loader import get_template
from django.test import TestCase
from django.urls import reverse

from orders.models import Order, RefundRequest
from support.models import Conversation, Message


class AdminDeskTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_superuser(username="admin")
        customer = User.objects.create_user(username="amy", first_name="Amy", last_name="Stone")
        cls.order = Order.objects.create(user=customer, status="delivered", total_amount="48.50")
        cls.refund = RefundRequest.objects.create(order=cls.order, reason="Broken product")
        cls.thread = Conversation.objects.create(user=customer, order=cls.order, title="Damage")
        Message.objects.create(conversation=cls.thread, role="user", content="A <broken> item")
        Message.objects.create(conversation=cls.thread, role="assistant", content="Under review")

    def setUp(self):
        self.client.force_login(self.manager)

    def test_admin_uses_the_apps_templates_and_assets(self):
        root = Path(__file__).resolve().parent
        for name in ("admin/base_site.html", "admin/index.html", "admin/change_list.html"):
            self.assertEqual(Path(get_template(name).origin.name), root / "templates" / name)
        for name in ("desk.css", "desk.js", "theme.js", "icons.svg"):
            asset = f"super_admin/{name}"
            self.assertEqual(Path(finders.find(asset)), root / "static" / asset)

    def test_theme_switch_is_available_before_and_after_sign_in(self):
        pages = [
            self.client.get(reverse("admin:index")),
            self.client.get(reverse("admin:orders_order_changelist")),
        ]
        self.client.logout()
        pages.append(self.client.get(reverse("admin:login")))
        for page in pages:
            self.assertContains(page, "super_admin/theme.js", count=1)
            self.assertContains(page, 'aria-label="Light theme"', count=1)
            self.assertContains(page, 'aria-label="Dark theme"', count=1)

    def test_overview_and_record_pages(self):
        response = self.client.get(reverse("admin:index"))
        self.assertContains(response, "Amy Stone")
        self.assertContains(response, "$48.50")
        self.assertContains(response, "Broken product")
        self.assertContains(response, "Damage")
        for app in response.context["app_list"]:
            for model in app["models"]:
                for url in (model["admin_url"], model["add_url"]):
                    if url:
                        with self.subTest(url=url):
                            self.assertEqual(self.client.get(url).status_code, 200)

    def test_order_search_and_filters_can_be_combined(self):
        url = reverse("admin:orders_order_changelist")
        result = self.client.get(url, {"q": "Stone", "status__exact": "delivered"})
        self.assertContains(result, "state-delivered")
        self.assertEqual(result.context["cl"].result_count, 1)
        empty = self.client.get(url, {"q": "Stone", "status__exact": "cancelled"})
        self.assertContains(empty, "Clear search and filters")
        self.assertEqual(empty.context["cl"].result_count, 0)

    def test_conversation_displays_escaped_messages_in_order(self):
        url = reverse("admin:support_conversation_change", args=[self.thread.pk])
        response = self.client.get(url)
        self.assertContains(response, "A &lt;broken&gt; item")
        self.assertContains(response, "Under review")
        self.assertLess(
            response.content.index(b"A &lt;broken"), response.content.index(b"Under review")
        )
        messages = self.client.get(
            reverse("admin:support_message_changelist"), {"conversation__id__exact": self.thread.pk}
        )
        self.assertEqual(messages.context["cl"].result_count, 2)

    def test_read_only_staff_cannot_see_unpermitted_records_or_transcript(self):
        reviewer = User.objects.create_user(username="reviewer", is_staff=True)
        reviewer.user_permissions.add(Permission.objects.get(codename="view_conversation"))
        self.client.force_login(reviewer)
        home = self.client.get(reverse("admin:index"))
        self.assertContains(home, "Damage")
        self.assertNotContains(home, "Recent orders")
        self.assertNotContains(home, "Broken product")
        self.assertNotContains(home, reverse("admin:orders_order_add"))
        page = self.client.get(reverse("admin:support_conversation_change", args=[self.thread.pk]))
        self.assertNotContains(page, "Under review")
        self.assertNotContains(page, "Manage messages")
        self.assertEqual(
            self.client.get(reverse("admin:support_message_changelist")).status_code, 403
        )
