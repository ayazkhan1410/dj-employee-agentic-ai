from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient


class SwaggerTests(TestCase):
    def test_swagger_loads_and_schema_covers_application_operations(self):
        client = APIClient()
        docs = client.get("/api/docs/")
        self.assertContains(docs, "Brightcart API")
        self.assertContains(docs, "/api/schema/")

        response = client.get("/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")
        self.assertEqual(response.status_code, 200)
        schema = response.json()
        paths = schema["paths"]
        expected = {
            "/api/auth/signup/": {"post": "201"},
            "/api/auth/login/": {"post": "200"},
            "/api/auth/logout/": {"post": "200"},
            "/api/auth/me/": {"get": "200"},
            "/api/token/refresh/": {"post": "200"},
            "/api/orders/": {"get": "200", "post": "201"},
            "/api/orders/{id}/": {"get": "200", "put": "200", "patch": "200", "delete": "204"},
            "/api/orders/dashboard/": {"get": "200"},
            "/api/support/agent-logs/": {"get": "200"},
            "/api/support/chat/": {"get": "200", "post": "200"},
            "/api/support/chat/{order_id}/": {"get": "200", "post": "200"},
        }
        public_paths = {
            "/api/auth/signup/", "/api/auth/login/", "/api/auth/logout/", "/api/token/refresh/",
        }
        for path, operations in expected.items():
            self.assertEqual(set(paths[path]), set(operations))
            for method, success_status in operations.items():
                with self.subTest(path=path, method=method):
                    operation = paths[path][method]
                    self.assertTrue(operation["summary"])
                    self.assertIn(success_status, operation["responses"])
                    self.assertEqual(
                        operation.get("security", []),
                        [] if path in public_paths else [{"jwtAuth": []}],
                    )
                    if method in {"post", "put", "patch"}:
                        self.assertIn("application/json", operation["requestBody"]["content"])

        security = schema["components"]["securitySchemes"]["jwtAuth"]
        self.assertEqual((security["type"], security["scheme"]), ("http", "bearer"))
        components = schema["components"]["schemas"]
        login = paths["/api/auth/login/"]["post"]["requestBody"]["content"]["application/json"]
        login_fields = components[login["schema"]["$ref"].rsplit("/", 1)[-1]]["properties"]
        self.assertEqual(set(login_fields), {"email", "password"})
        refresh = paths["/api/token/refresh/"]["post"]["requestBody"]["content"]["application/json"]
        refresh_fields = components[refresh["schema"]["$ref"].rsplit("/", 1)[-1]]["properties"]
        self.assertEqual(set(refresh_fields), {"refresh"})
        order_list = paths["/api/orders/"]["get"]
        self.assertEqual(
            {parameter["name"] for parameter in order_list["parameters"]},
            {
                "page",
                "page_size",
                "status",
                "carrier",
                "search",
                "tracking_number",
                "shipping_address",
                "customer_phone",
                "min_total",
                "max_total",
                "created_after",
                "created_before",
                "ordering",
            },
        )
        partial_update = paths["/api/orders/{id}/"]["patch"]
        request = partial_update["requestBody"]["content"]["application/json"]["schema"]
        self.assertFalse(components[request["$ref"].rsplit("/", 1)[-1]].get("required"))

    def test_requests_supported_by_swagger(self):
        client = APIClient()
        credentials = {"email": "swagger@example.com", "password": "Example-Test-32719!"}
        signup = client.post(
            "/api/auth/signup/", {"name": "Swagger Tester", **credentials}, format="json"
        )
        self.assertEqual(signup.status_code, 201)
        self.assertEqual(client.get("/api/orders/").status_code, 401)

        login = client.post("/api/auth/login/", credentials, format="json")
        self.assertEqual(login.status_code, 200)
        self.assertEqual(set(login.json()), {"access", "refresh", "user"})
        refresh = client.post(
            "/api/token/refresh/", {"refresh": login.json()["refresh"]}, format="json"
        )
        self.assertEqual(refresh.status_code, 200)
        self.assertEqual(set(refresh.json()), {"access", "refresh"})
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.json()['access']}")
        self.assertEqual(client.get("/api/auth/me/").json(), signup.json()["user"])

        created = client.post("/api/orders/", {"total_amount": "29.99"}, format="json")
        self.assertEqual(created.status_code, 201)
        order_id = created.json()["id"]
        order_url = f"/api/orders/{order_id}/"
        self.assertEqual(client.get(order_url).json(), created.json())
        orders = client.get("/api/orders/?status=pending&page_size=1").json()
        self.assertEqual(
            orders, {"count": 1, "next": None, "previous": None, "results": [created.json()]}
        )
        self.assertEqual(
            client.get("/api/orders/dashboard/").json()["recent_orders"], [created.json()]
        )

        revised = client.put(order_url, {"total_amount": "32.50"}, format="json")
        self.assertEqual(revised.status_code, 200)
        self.assertEqual(revised.json()["total_amount"], "32.50")
        updated = client.patch(order_url, {"status": "cancelled"}, format="json")
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["status"], "cancelled")
        self.assertEqual(updated.json()["total_amount"], "32.50")

        general_chat = "/api/support/chat/"
        self.assertEqual(client.get(general_chat).json(), {"message": "Hello, world!"})
        message = {"message": "Where is my order?"}
        self.assertEqual(client.post(general_chat, message, format="json").status_code, 200)
        chat_url = f"{general_chat}{order_id}/"
        self.assertEqual(
            client.get(chat_url).json(),
            {"conversation_id": None, "order_id": order_id, "messages": []},
        )
        with patch("support.views.support_agent_v2", return_value="Your order has shipped."):
            reply = client.post(chat_url, message, format="json")
        self.assertEqual(reply.status_code, 200)
        history = client.get(chat_url).json()
        self.assertEqual(history["conversation_id"], reply.json()["conversation_id"])
        self.assertEqual([row["role"] for row in history["messages"]], ["user", "assistant"])
        logs = client.get("/api/support/agent-logs/?event_type=final")
        self.assertEqual(logs.status_code, 200)
        self.assertEqual(logs.json()["filters"]["event_type"], "final")

        deleted = client.delete(order_url)
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(deleted.content, b"")
        self.assertEqual(client.get(order_url).status_code, 404)
