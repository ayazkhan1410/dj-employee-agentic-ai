from datetime import timedelta
from io import BytesIO

from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from orders.models import Order, RefundRequest
from support.models import AgentLog, Conversation, Message

from .models import RecycleBatch, SavedFilter, Visit


class AdminFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_superuser(username="manager", password="sample-test-pass")
        cls.customer = User.objects.create_user(username="customer")
        cls.order = Order.objects.create(user=cls.customer, total_amount="24.95")
        cls.second = Order.objects.create(user=cls.customer, total_amount="52.15")
        cls.refund = RefundRequest.objects.create(order=cls.order, reason="=SUM(A1)")
        cls.thread = Conversation.objects.create(user=cls.customer, order=cls.order, title="Return")
        cls.message = Message.objects.create(conversation=cls.thread, role="user", content="Hi")
        cls.log = AgentLog.objects.create(conversation=cls.thread, event_type="support")
        cls.orders = reverse("admin:orders_order_changelist")
        cls.detail = reverse("admin:orders_order_change", args=[cls.order.pk])

    def setUp(self):
        self.client.force_login(self.staff)

    def test_inclusive_dates_filter_search_and_export(self):
        day = timezone.localdate()
        Order.objects.filter(pk=self.second.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )
        params = f"?q=customer&start={day}&end={day}&status__exact=pending"
        result = self.client.get(self.orders + params)
        self.assertEqual(result.context["cl"].result_count, 1)
        data = self.client.post(self.orders + params, {"desk": "csv"}).content.decode("utf-8-sig")
        self.assertIn("24.95", data)
        self.assertNotIn("52.15", data)
        invalid = self.client.get(self.orders, {"start": "2026-01-02", "end": "2026-01-01"})
        self.assertContains(invalid, "Choose valid dates")
        self.assertEqual(invalid.context["cl"].result_count, 0)

    def test_downloads_safe_and_complete(self):
        url = reverse("admin:orders_refundrequest_changelist")
        self.assertContains(self.client.post(url, {"desk": "csv"}), "'=SUM(A1)")
        file = self.client.post(url, {"desk": "xlsx"})
        sheet = load_workbook(BytesIO(file.content)).active
        self.assertEqual(sheet["D2"].data_type, "s")
        self.assertEqual(sheet["D2"].value, "=SUM(A1)")
        Message.objects.filter(pk=self.message.pk).update(content="Line <special>&\n" * 240)
        pdf = self.client.post(reverse("admin:support_message_changelist"), {"desk": "pdf"})
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        users = self.client.post(reverse("admin:auth_user_changelist"), {"desk": "csv"})
        self.assertNotContains(users, "Password")
        self.assertNotContains(users, self.staff.password)
        subset = self.client.post(
            self.orders, {"action": "export_csv", "index": 0, "_selected_action": self.second.pk}
        )
        self.assertContains(subset, "52.15")
        self.assertNotContains(subset, "24.95")

    def test_dashboard_and_profile(self):
        self.assertContains(self.client.get(reverse("admin:index")), "2 orders")
        response = self.client.get(reverse("super_admin:customer", args=[self.customer.pk]))
        self.assertContains(response, "$77.10")
        self.assertContains(response, "Return")
        self.assertContains(response, "=SUM(A1)")
        self.assertEqual(response.context["orders"].paginator.count, 2)

    def test_private_workspace_and_columns(self):
        self.client.post(self.orders + "?q=customer", {"desk": "save", "name": "My customers"})
        self.client.post(self.orders, {"desk": "columns", "column": ["status_label"]})
        page = self.client.get(self.orders)
        self.assertNotContains(page, "column-shipping")
        self.assertContains(page, "column-reference")
        self.client.get(self.detail)
        visit = Visit.objects.get()
        url = reverse("super_admin:bookmark", args=[visit.pk])
        self.client.post(url, {"pin": "1"})
        self.client.get(self.detail)
        self.assertTrue(Visit.objects.get().bookmarked)
        page = self.client.get(reverse("super_admin:workspace"))
        self.assertContains(page, "My customers")
        self.assertContains(page, self.detail)
        self.client.force_login(User.objects.create_superuser(username="other"))
        self.assertEqual(self.client.post(url, {"pin": "0"}).status_code, 404)
        self.assertNotContains(self.client.get(reverse("super_admin:workspace")), "My customers")
        self.assertContains(self.client.get(self.orders), "column-shipping")
        self.assertEqual(
            self.client.post(
                reverse("super_admin:remove_filter", args=[SavedFilter.objects.get().pk])
            ).status_code,
            404,
        )

    def test_bulk_order_status_requires_confirmation_and_logs_each_change(self):
        form = {"action": "update_status", "_selected_action": [self.order.pk, self.second.pk]}
        response = self.client.post(self.orders, {**form, "index": 0})
        self.assertContains(response, "2 selected orders")
        self.assertEqual(Order.objects.filter(status="pending").count(), 2)
        response = self.client.post(self.orders, {**form, "confirm": "1", "status": "unknown"})
        self.assertEqual(response.status_code, 400)
        response = self.client.post(self.orders, {**form, "confirm": "1", "status": "delivered"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Order.objects.filter(status="delivered", delivered_at__isnull=False).count(), 2
        )
        self.assertEqual(
            LogEntry.objects.filter(change_message__contains="to Delivered").count(), 2
        )

    def test_recycle_honors_separate_batches_and_parent_relationship(self):
        for route, pk in [("support_message", self.message.pk), ("orders_order", self.order.pk)]:
            url = reverse(f"admin:{route}_delete", args=[pk])
            self.assertContains(self.client.get(url), "Move to recycle bin")
            self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 302)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(Order.all_objects.count(), 2)
        self.assertFalse(Conversation.objects.exists())
        self.assertFalse(AgentLog.objects.exists())
        self.assertFalse(RefundRequest.objects.exists())
        self.assertContains(self.client.get(reverse("super_admin:recycle")), "4 records")

        def restore(label):
            batch = RecycleBatch.objects.get(model_label=label)
            return self.client.post(reverse("super_admin:restore", args=[batch.pk]), follow=True)

        self.assertContains(restore("support.message"), "Restore the related conversation first")
        restore("orders.order")
        self.assertEqual(Order.objects.count(), 2)
        self.assertTrue(AgentLog.objects.exists())
        self.assertTrue(RefundRequest.objects.exists())
        self.assertFalse(Message.objects.exists())
        self.assertNotContains(
            self.client.get(reverse("admin:support_conversation_change", args=[self.thread.pk])),
            ">Hi<",
        )
        restore("support.message")
        self.assertEqual(Message.objects.get().content, "Hi")
        self.assertFalse(RecycleBatch.objects.exists())

    def test_bulk_recycle(self):
        data = {"action": "delete_selected", "_selected_action": [self.order.pk, self.second.pk]}
        self.assertContains(
            self.client.post(self.orders, {**data, "index": 0}), "Move to recycle bin"
        )
        self.client.post(self.orders, {**data, "post": "yes"})
        self.assertFalse(Order.objects.exists())
        self.assertEqual(Order.all_objects.count(), 2)
        self.assertEqual(RecycleBatch.objects.count(), 2)

    def test_staff_permissions(self):
        staff = User.objects.create_user(username="viewer", is_staff=True)
        staff.user_permissions.add(
            *Permission.objects.filter(codename__in=["view_order", "delete_order"])
        )
        self.client.force_login(staff)
        self.assertEqual(self.client.get(reverse("super_admin:activity")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("super_admin:customer", args=[self.customer.pk])).status_code,
            403,
        )
        self.assertNotContains(self.client.get(self.orders), "update_status")
        self.assertEqual(
            self.client.post(
                reverse("admin:orders_order_delete", args=[self.order.pk]), {"post": "yes"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("admin:support_message_changelist"), {"desk": "csv"}
            ).status_code,
            403,
        )
        self.assertEqual(Order.objects.count(), 2)

    def test_admin_login_logout_activity(self):
        self.client.logout()
        self.client.post(
            reverse("admin:login"), {"username": "manager", "password": "sample-test-pass"}
        )
        self.client.post(reverse("admin:logout"))
        self.client.force_login(self.staff)
        activity = self.client.get(reverse("super_admin:activity"), {"kind": "session"})
        self.assertContains(activity, "Signed in")
        self.assertContains(activity, "Signed out")
