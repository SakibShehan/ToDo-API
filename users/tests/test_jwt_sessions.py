from django.test import override_settings
from rest_framework.test import APITestCase

from config.factories import FAST_HASHERS, TEST_PASSWORD, make_user


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class JWTRotationAndLogoutTests(APITestCase):
    def setUp(self):
        self.user = make_user("alice@example.com", "Alice")
        response = self.client.post(
            "/api/auth/login",
            {"email": "alice@example.com", "password": TEST_PASSWORD},
            format="json",
        )
        self.tokens = response.json()

    def test_refresh_rotates_token_and_rejects_reuse(self):
        response = self.client.post(
            "/api/auth/refresh", {"refresh": self.tokens["refresh"]}, format="json"
        )

        self.assertEqual(response.status_code, 200)
        rotated = response.json()["refresh"]
        self.assertNotEqual(rotated, self.tokens["refresh"])
        self.assertEqual(
            self.client.post(
                "/api/auth/refresh", {"refresh": self.tokens["refresh"]}, format="json"
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/refresh", {"refresh": rotated}, format="json"
            ).status_code,
            200,
        )

    def test_logout_requires_own_refresh_token_and_blacklists_it(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.tokens['access']}")
        response = self.client.post(
            "/api/auth/logout", {"refresh": self.tokens["refresh"]}, format="json"
        )

        self.assertEqual(response.status_code, 205)
        self.assertEqual(
            self.client.post(
                "/api/auth/refresh", {"refresh": self.tokens["refresh"]}, format="json"
            ).status_code,
            401,
        )

    def test_logout_rejects_another_users_refresh_token(self):
        other = make_user("bob@example.com", "Bob")
        from rest_framework_simplejwt.tokens import RefreshToken

        other_refresh = str(RefreshToken.for_user(other))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.tokens['access']}")

        response = self.client.post(
            "/api/auth/logout", {"refresh": other_refresh}, format="json"
        )

        self.assertEqual(response.status_code, 400)
