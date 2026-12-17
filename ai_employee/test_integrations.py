from unittest import skipUnless

from axes.models import AccessAttempt
from axes.utils import reset
from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from orders.models import Order
from super_admin.models import RecycleBatch


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class LoginProtectionTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_superuser(
            username="teststaff", email="staff@example.com", password="local-test-password"
        )
        self.api = APIClient()

    def sign_in(self, password, email="STAFF@example.com", ip="127.0.0.1"):
        return self.api.post(
            reverse("login"), {"email": email, "password": password}, format="json", REMOTE_ADDR=ip
        )

    def test_api_lockout_normalizes_email_and_limits_one_ip(self):
        for _ in range(4):
            self.assertEqual(self.sign_in("wrong-password").status_code, 400)
        self.assertEqual(self.sign_in("wrong-password", "staff@example.com").status_code, 429)
        locked = self.sign_in("local-test-password")
        self.assertEqual(locked.status_code, 429)
        self.assertEqual(set(locked.json()), {"detail"})
        self.assertEqual(self.sign_in("local-test-password", ip="192.0.2.1").status_code, 200)
        reset(username="staff@example.com")
        result = self.sign_in("local-test-password")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["user"]["id"], self.staff.pk)
        self.assertIn("access", result.json())
        self.assertNotIn("_auth_user_id", self.api.session)

    def test_unknown_inactive_and_username_only_are_rejected(self):
        self.assertEqual(self.sign_in("local-test-password", "teststaff").status_code, 400)
        self.assertEqual(
            self.sign_in("local-test-password", "unknown@example.com").status_code, 400
        )
        self.assertTrue(AccessAttempt.objects.filter(username="unknown@example.com").exists())
        self.staff.is_active = False
        self.staff.save()
        self.assertEqual(self.sign_in("local-test-password").status_code, 400)

    def test_admin_lockout_and_reset(self):
        url = reverse("admin:login")
        data = {"username": "teststaff", "password": "wrong-password"}
        for _ in range(4):
            self.assertEqual(self.client.post(url, data).status_code, 200)
        self.assertEqual(self.client.post(url, data).status_code, 429)
        data["password"] = "local-test-password"
        self.assertEqual(self.client.post(url, data).status_code, 429)
        self.assertNotIn("_auth_user_id", self.client.session)
        reset(username="teststaff")
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)


class OrderHistoryTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username="editor")
        self.client.force_login(self.admin)
        self.order = Order.objects.create(user=self.admin, total_amount="10.00")

    def test_bulk_edit_and_recycle_are_attributed_and_revisions_are_read_only(self):
        url = reverse("admin:orders_order_changelist")
        self.client.post(
            url,
            {
                "action": "update_status",
                "_selected_action": self.order.pk,
                "confirm": "1",
                "status": "shipped",
            },
        )
        self.client.post(
            reverse("admin:orders_order_delete", args=[self.order.pk]), {"post": "yes"}
        )
        self.client.post(reverse("super_admin:restore", args=[RecycleBatch.objects.get().pk]))
        revisions = list(self.order.history.order_by("history_id"))
        self.assertEqual(len(revisions), 4)
        self.assertEqual(revisions[1].status, "shipped")
        self.assertIsNotNone(revisions[2].archive_id)
        self.assertIsNone(revisions[3].archive_id)
        self.assertEqual([row.history_user_id for row in revisions[1:]], [self.admin.pk] * 3)
        listing = self.client.get(reverse("admin:orders_order_history", args=[self.order.pk]))
        self.assertContains(listing, "Bulk status update to Shipped")
        detail = reverse("admin:orders_order_simple_history", args=[self.order.pk, revisions[0].pk])
        self.assertEqual(self.client.get(detail).status_code, 200)
        self.assertEqual(self.client.post(detail, {"status": "pending"}).status_code, 405)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "shipped")

    def test_api_changes_have_customer_actor(self):
        api = APIClient()
        customer = User.objects.create_user(username="customer")
        api.force_authenticate(customer)
        result = api.post("/api/orders/", {"total_amount": "4.25"}, format="json")
        self.assertEqual(result.status_code, 201)
        entry = Order.history.get(id=result.json()["id"])
        self.assertEqual(entry.history_user_id, customer.pk)


class MonitoringTests(TransactionTestCase):
    @override_settings(HEALTH_CHECK_AUTH_TOKEN="")
    def test_health_endpoint(self):
        result = self.client.get(reverse("health_check"), HTTP_ACCEPT="application/json")
        self.assertEqual(result.status_code, 200)
        self.assertIn("Database", str(result.json()))
        self.assertIn("no-cache", result.headers["Cache-Control"])

    @override_settings(HEALTH_CHECK_AUTH_TOKEN="testtoken")
    def test_optional_health_token(self):
        url = reverse("health_check")
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(url, HTTP_AUTHORIZATION="Bearer wrong").status_code, 403)
        self.assertEqual(
            self.client.get(url, HTTP_AUTHORIZATION="Bearer testtoken").status_code, 200
        )

    def test_profiler_access(self):
        response = self.client.get("/silk/")
        if settings.ENABLE_SILK:
            self.assertIn(response.status_code, [302, 403])
        else:
            self.assertEqual(response.status_code, 404)

    @skipUnless(settings.ENABLE_SILK, "Requires DEBUG and ENABLE_SILK")
    def test_local_profiling_scope(self):
        from silk.models import Request

        self.client.force_login(User.objects.create_user(username="staff", is_staff=True))
        self.assertIn(self.client.get("/silk/").status_code, [302, 403])
        self.client.force_login(User.objects.create_superuser(username="owner"))
        self.assertEqual(self.client.get("/silk/").status_code, 200)
        self.client.get("/admin/")
        self.client.get("/admin/orders/order/")
        self.assertEqual(
            list(Request.objects.values_list("path", flat=True)), ["/admin/orders/order/"]
        )
