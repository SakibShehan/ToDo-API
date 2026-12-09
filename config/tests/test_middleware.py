from django.test import TestCase


class RequestLoggingMiddlewareTests(TestCase):
    def test_logs_method_path_status_and_time(self):
        with self.assertLogs("todo_api.requests", level="INFO") as logs:
            self.client.get("/api/todos")          # no token, so the status will be 401

        message = logs.records[0].getMessage()
        self.assertIn("GET", message)
        self.assertIn("/api/todos", message)
        self.assertIn("401", message)
        self.assertIn("ms", message)

    def test_query_string_is_not_logged(self):
        with self.assertLogs("todo_api.requests", level="INFO") as logs:
            self.client.get("/api/todos?search=secret")

        self.assertNotIn("secret", logs.records[0].getMessage())