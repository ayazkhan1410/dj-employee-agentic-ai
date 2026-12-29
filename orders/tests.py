from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from orders.models import Order


class CustomerStatusTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="status-customer")
        self.client.force_authenticate(self.user)

    def order(self, status):
        return Order.objects.create(user=self.user, total_amount=10, status=status)

    def test_customer_can_only_cancel_before_shipping(self):
        cases = [
            ("pending", "cancelled", 200), ("processing", "cancelled", 200),
            ("shipped", "cancelled", 400), ("delivered", "cancelled", 400),
            ("shipped", "delivered", 400), ("cancelled", "pending", 400),
            ("pending", "processing", 400), ("delivered", "delivered", 200),
        ]
        for old, new, code in cases:
            with self.subTest(old=old, new=new):
                order = self.order(old)
                response = self.client.patch(f"/api/orders/{order.pk}/", {"status": new})
                self.assertEqual(response.status_code, code)
                order.refresh_from_db()
                self.assertEqual(order.status, new if code == 200 else old)

    def test_replace_keeps_status_and_create_cannot_start_delivered(self):
        order = self.order("shipped")
        response = self.client.put(f"/api/orders/{order.pk}/", {"total_amount": "12.00"})
        self.assertEqual(response.data["status"], "shipped")
        body = {"total_amount": "5.00"}
        self.assertEqual(self.client.post("/api/orders/", body).data["status"], "pending")
        body["status"] = "delivered"
        self.assertEqual(self.client.post("/api/orders/", body).status_code, 400)
