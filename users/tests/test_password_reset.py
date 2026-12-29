import re

from django.core import mail
from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

from config.factories import FAST_HASHERS, TEST_PASSWORD, make_user

User = get_user_model()

RESET_URL = "/api/auth/password-reset"
CONFIRM_URL = "/api/auth/password-reset/confirm"


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PASSWORD_HASHERS=FAST_HASHERS,
)
class PasswordResetTests(APITestCase):
    def setUp(self):
        self.user = make_user("alice@example.com", "Alice")

    def request_reset(self, email="alice@example.com"):
        return self.client.post(RESET_URL, {"email": email}, format="json")

    def reset_values(self):
        body = mail.outbox[0].body
        uid = re.search(r"^uid: (.+)$", body, re.MULTILINE).group(1)
        token = re.search(r"^token: (.+)$", body, re.MULTILINE).group(1)
        return uid, token

    def test_request_returns_same_response_for_existing_and_unknown_email(self):
        expected = {
            "detail": "If the account exists, password reset instructions will be sent."
        }
        response = self.request_reset()

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json(), expected)
        self.assertEqual(len(mail.outbox), 1)

        mail.outbox.clear()
        unknown = self.request_reset("nobody@example.com")
        self.assertEqual(unknown.status_code, 202)
        self.assertEqual(unknown.json(), expected)
        self.assertEqual(mail.outbox, [])

    def test_reset_changes_password_and_revokes_existing_jwt_tokens(self):
        login = self.client.post(
            "/api/auth/login",
            {"email": "alice@example.com", "password": TEST_PASSWORD},
            format="json",
        ).json()
        self.request_reset()
        uid, token = self.reset_values()

        response = self.client.post(
            CONFIRM_URL,
            {"uid": uid, "token": token, "new_password": "New-Strong-Pass-2026"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("New-Strong-Pass-2026"))
        self.assertEqual(
            self.client.post(
                "/api/auth/refresh", {"refresh": login["refresh"]}, format="json"
            ).status_code,
            401,
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login['access']}")
        self.assertEqual(self.client.get("/api/todos").status_code, 401)

    def test_reset_token_is_single_use_and_rejects_weak_password(self):
        self.request_reset()
        uid, token = self.reset_values()
        weak_password = self.client.post(
            CONFIRM_URL,
            {"uid": uid, "token": token, "new_password": "12345678"},
            format="json",
        )
        self.assertEqual(weak_password.status_code, 400)
        self.assertIn("new_password", weak_password.json()["error"])

        reset = self.client.post(
            CONFIRM_URL,
            {"uid": uid, "token": token, "new_password": "New-Strong-Pass-2026"},
            format="json",
        )
        self.assertEqual(reset.status_code, 200)

        reused = self.client.post(
            CONFIRM_URL,
            {"uid": uid, "token": token, "new_password": "Another-Strong-Pass-2026"},
            format="json",
        )
        self.assertEqual(reused.status_code, 400)

    def test_invalid_reset_token_does_not_change_password(self):
        self.request_reset()
        uid, _ = self.reset_values()
        response = self.client.post(
            CONFIRM_URL,
            {"uid": uid, "token": "invalid", "new_password": "New-Strong-Pass-2026"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(TEST_PASSWORD))

    def test_malformed_user_id_returns_validation_error(self):
        response = self.client.post(
            CONFIRM_URL,
            {"uid": "not-a-valid-user-id", "token": "invalid", "new_password": "New-Strong-Pass-2026"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_reset_for_inactive_user_does_not_send_email(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.request_reset()

        self.assertEqual(response.status_code, 202)
        self.assertEqual(mail.outbox, [])
        self.assertFalse(User.objects.get(pk=self.user.pk).is_active)
