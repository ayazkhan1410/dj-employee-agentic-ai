from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()
CREDENTIALS = {"email": "jwt@example.com", "password": "Example-Test-32719!"}


class TokenBlacklistTests(APITestCase):
    def setUp(self):
        User.objects.create_user("jwt@example.com", CREDENTIALS["email"], CREDENTIALS["password"])
        self.tokens = self.client.post("/api/auth/login/", CREDENTIALS, format="json").json()

    def refresh(self, token):
        return self.client.post("/api/token/refresh/", {"refresh": token}, format="json")

    def test_refresh_rotates_and_blacklists_the_old_token(self):
        first = self.refresh(self.tokens["refresh"])
        self.assertEqual(first.status_code, 200)
        self.assertNotEqual(first.json()["refresh"], self.tokens["refresh"])
        self.assertEqual(self.refresh(self.tokens["refresh"]).status_code, 401)  # reuse is refused
        self.assertEqual(self.refresh(first.json()["refresh"]).status_code, 200)

    def test_logout_blacklists_the_refresh_token(self):
        out = self.client.post("/api/auth/logout/", {"refresh": self.tokens["refresh"]}, format="json")
        self.assertEqual(out.status_code, 200)
        self.assertEqual(self.refresh(self.tokens["refresh"]).status_code, 401)
        again = self.client.post("/api/auth/logout/", {"refresh": self.tokens["refresh"]}, format="json")
        self.assertEqual(again.status_code, 401)
