from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

from config.factories import FAST_HASHERS, TEST_PASSWORD, make_user
from todos.models import Todo

User = get_user_model()

REGISTER_URL = "/api/auth/register"
LOGIN_URL = "/api/auth/login"
TODOS_URL = "/api/todos"


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class RegisterAPITests(APITestCase):
    def payload(self, **overrides):
        data = {"name": "Alice", "email": "alice@example.com", "password": TEST_PASSWORD}
        data.update(overrides)
        return data

    def test_register_returns_201_without_the_password(self):
        res = self.client.post(REGISTER_URL, self.payload(), format="json")

        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(set(body), {"id", "name", "email"})
        self.assertEqual(body["name"], "Alice")
        self.assertEqual(body["email"], "alice@example.com")

    def test_password_is_stored_hashed(self):
        self.client.post(REGISTER_URL, self.payload(), format="json")
        user = User.objects.get(username="alice@example.com")

        self.assertNotEqual(user.password, TEST_PASSWORD)
        self.assertTrue(user.check_password(TEST_PASSWORD))

    def test_duplicate_email_returns_400(self):
        make_user("alice@example.com")
        res = self.client.post(REGISTER_URL, self.payload(email="Alice@Example.com"), format="json")

        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json(), {"error": "email: Email is already registered.", "code": 400})

    def test_weak_password_returns_400(self):
        res = self.client.post(REGISTER_URL, self.payload(password="12345678"), format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("password", res.json()["error"])

    def test_missing_fields_return_400(self):
        res = self.client.post(REGISTER_URL, {}, format="json")
        self.assertEqual(res.status_code, 400)
        for field in ("name", "email", "password"):
            self.assertIn(field, res.json()["error"])


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class LoginAPITests(APITestCase):
    def setUp(self):
        make_user("alice@example.com", "Alice")

    def test_login_returns_tokens_and_user(self):
        res = self.client.post(
            LOGIN_URL, {"email": "alice@example.com", "password": TEST_PASSWORD}, format="json"
        )

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["access"])
        self.assertTrue(body["refresh"])
        self.assertEqual(body["user"]["email"], "alice@example.com")
        self.assertNotIn("password", body["user"])

    def test_login_email_is_case_insensitive(self):
        res = self.client.post(
            LOGIN_URL, {"email": "ALICE@EXAMPLE.COM", "password": TEST_PASSWORD}, format="json"
        )
        self.assertEqual(res.status_code, 200)

    def test_wrong_password_returns_401(self):
        res = self.client.post(
            LOGIN_URL, {"email": "alice@example.com", "password": "wrong-password"}, format="json"
        )
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json(), {"error": "Invalid email or password.", "code": 401})

    def test_unknown_email_returns_the_same_401(self):
        res = self.client.post(
            LOGIN_URL, {"email": "ghost@example.com", "password": TEST_PASSWORD}, format="json"
        )
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json(), {"error": "Invalid email or password.", "code": 401})

    def test_missing_password_returns_400(self):
        res = self.client.post(LOGIN_URL, {"email": "alice@example.com"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("password", res.json()["error"])


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class TokenFlowTests(APITestCase):
    """The real flow: login, then send the access token as a Bearer header."""

    def setUp(self):
        self.alice = make_user("alice@example.com", "Alice")

    def login(self):
        res = self.client.post(
            LOGIN_URL, {"email": "alice@example.com", "password": TEST_PASSWORD}, format="json"
        )
        return res.json()

    def test_access_token_grants_access(self):
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(self.client.get(TODOS_URL).status_code, 200)

    def test_todo_created_with_a_real_token_belongs_to_that_user(self):
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        res = self.client.post(TODOS_URL, {"title": "Mine"}, format="json")

        self.assertEqual(res.status_code, 201)
        self.assertEqual(Todo.objects.get(pk=res.json()["id"]).user, self.alice)

    def test_refresh_token_is_rejected_as_a_bearer_token(self):
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['refresh']}")

        res = self.client.get(TODOS_URL)
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["code"], 401)

    def test_garbage_token_returns_401(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer abc.def.ghi")
        res = self.client.get(TODOS_URL)
        self.assertEqual(res.status_code, 401)
        self.assertEqual(set(res.json()), {"error", "code"})

    def test_missing_token_returns_401(self):
        res = self.client.get(TODOS_URL)
        self.assertEqual(res.status_code, 401)
        self.assertEqual(
            res.json(), {"error": "Authentication credentials were not provided.", "code": 401}
        )