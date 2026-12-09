from django.test import SimpleTestCase

from config.exceptions import _flatten, custom_exception_handler


class FlattenTests(SimpleTestCase):
    def test_plain_string(self):
        self.assertEqual(_flatten("boom"), "boom")

    def test_list_is_joined(self):
        self.assertEqual(_flatten(["a.", "b."]), "a. b.")

    def test_field_errors_get_a_field_prefix(self):
        self.assertEqual(_flatten({"title": ["Too long."]}), "title: Too long.")

    def test_detail_and_non_field_errors_have_no_prefix(self):
        self.assertEqual(_flatten({"detail": "Not found."}), "Not found.")
        self.assertEqual(_flatten({"non_field_errors": ["Bad."]}), "Bad.")

    def test_multiple_fields(self):
        data = {"title": ["A."], "email": ["B."]}
        self.assertEqual(_flatten(data), "title: A. email: B.")


class UnhandledExceptionTests(SimpleTestCase):
    def test_returns_generic_500_and_logs_the_details(self):
        try:
            raise RuntimeError("secret database details")
        except RuntimeError as exc:
            with self.assertLogs("todo_api.errors", level="ERROR") as logs:
                response = custom_exception_handler(exc, {"view": object()})

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.data, {"error": "Internal server error", "code": 500})
        self.assertNotIn("secret", str(response.data))                 # client sees nothing internal
        self.assertTrue(any("secret database details" in line for line in logs.output))  # logs do