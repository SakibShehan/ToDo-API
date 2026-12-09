from django.test import SimpleTestCase, TestCase, override_settings

from config.factories import FAST_HASHERS, TEST_PASSWORD, make_user
from users.serializers import LoginSerializer, RegisterSerializer, UserSerializer


def valid_data(**overrides):
    data = {"name": "Alice", "email": "alice@example.com", "password": TEST_PASSWORD}
    data.update(overrides)
    return data


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class RegisterSerializerTests(TestCase):
    def test_valid_data_creates_user_with_hashed_password(self):
        serializer = RegisterSerializer(data=valid_data())
        self.assertTrue(serializer.is_valid(), serializer.errors)
        user = serializer.save()

        self.assertEqual(user.username, "alice@example.com")
        self.assertEqual(user.email, "alice@example.com")
        self.assertEqual(user.first_name, "Alice")
        self.assertNotEqual(user.password, TEST_PASSWORD)      # never stored as plain text
        self.assertTrue(user.check_password(TEST_PASSWORD))

    def test_email_is_lowercased(self):
        serializer = RegisterSerializer(data=valid_data(email="Alice@Example.COM"))
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["email"], "alice@example.com")

    def test_duplicate_email_is_rejected_ignoring_case(self):
        make_user("alice@example.com")
        serializer = RegisterSerializer(data=valid_data(email="ALICE@example.com"))
        self.assertFalse(serializer.is_valid())
        self.assertEqual(serializer.errors["email"][0], "Email is already registered.")

    def test_weak_passwords_are_rejected(self):
        for password in ("12345678", "password", "short1"):
            with self.subTest(password=password):
                serializer = RegisterSerializer(data=valid_data(password=password))
                self.assertFalse(serializer.is_valid())
                self.assertIn("password", serializer.errors)

    def test_invalid_email_is_rejected(self):
        serializer = RegisterSerializer(data=valid_data(email="not-an-email"))
        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)

    def test_name_is_required(self):
        data = valid_data()
        del data["name"]
        serializer = RegisterSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn("name", serializer.errors)


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class UserSerializerTests(TestCase):
    def test_exposes_only_safe_fields(self):
        data = UserSerializer(make_user()).data
        self.assertEqual(set(data), {"id", "name", "email"})
        self.assertEqual(data["name"], "Alice")


class LoginSerializerTests(SimpleTestCase):
    def test_valid_data(self):
        serializer = LoginSerializer(data={"email": "alice@example.com", "password": "x"})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_missing_password_is_rejected(self):
        serializer = LoginSerializer(data={"email": "alice@example.com"})
        self.assertFalse(serializer.is_valid())
        self.assertIn("password", serializer.errors)

    def test_invalid_email_is_rejected(self):
        serializer = LoginSerializer(data={"email": "nope", "password": "x"})
        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)