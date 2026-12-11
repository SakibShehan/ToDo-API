from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from config.factories import FAST_HASHERS, TEST_PASSWORD, make_admin, make_staff, make_user

User = get_user_model()

ADMIN_URL = "/admin/"
LOGIN_URL = "/admin/login/"


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class AdminAccessTests(TestCase):
    def setUp(self):
        self.regular = make_user("regular@example.com", "Regular")
        self.staff = make_staff("staff@example.com")
        self.superuser = make_admin("admin@example.com")

    def test_anonymous_user_is_sent_to_the_login_page(self):
        res = self.client.get(ADMIN_URL)
        self.assertRedirects(res, f"{LOGIN_URL}?next={ADMIN_URL}")

    def test_regular_user_cannot_open_the_dashboard(self):
        self.client.force_login(self.regular)
        res = self.client.get(ADMIN_URL)
        self.assertEqual(res.status_code, 302)
        self.assertTrue(res["Location"].startswith(LOGIN_URL))

    def test_regular_user_cannot_log_in_through_the_admin_form(self):
        res = self.client.post(
            LOGIN_URL,
            {"username": "regular@example.com", "password": TEST_PASSWORD, "next": ADMIN_URL},
        )
        self.assertEqual(res.status_code, 200)             # form shown again, not redirected in
        self.assertContains(res, "staff account")

    def test_staff_and_superuser_can_open_the_dashboard(self):
        for user in (self.staff, self.superuser):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertEqual(self.client.get(ADMIN_URL).status_code, 200)

    def test_superuser_can_log_in_through_the_admin_form(self):
        res = self.client.post(
            LOGIN_URL,
            {"username": "admin@example.com", "password": TEST_PASSWORD, "next": ADMIN_URL},
        )
        self.assertRedirects(res, ADMIN_URL)

    def test_dashboard_uses_the_custom_title(self):
        self.client.force_login(self.superuser)
        self.assertContains(self.client.get(ADMIN_URL), "Todo API Admin")

    def test_api_registration_never_creates_staff_users(self):
        res = APIClient().post(
            "/api/auth/register",
            {
                "name": "Mallory",
                "email": "mallory@example.com",
                "password": TEST_PASSWORD,
                "is_staff": True,
                "is_superuser": True,
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        user = User.objects.get(username="mallory@example.com")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)