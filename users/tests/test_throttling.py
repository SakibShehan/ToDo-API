from unittest.mock import patch

from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase
from rest_framework.throttling import SimpleRateThrottle

from config.factories import FAST_HASHERS, make_user

LOCMEM = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "throttle-tests",
    }
}


@override_settings(CACHES=LOCMEM, PASSWORD_HASHERS=FAST_HASHERS)
class ThrottlingTests(APITestCase):
    def setUp(self):
        cache.clear()
        # Tiny limits so the tests stay fast
        patcher = patch.object(
            SimpleRateThrottle,
            "THROTTLE_RATES",
            {"user": "3/min", "anon": "2/min", "login": "2/min"},
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.alice = make_user("alice@example.com", "Alice")
        self.bob = make_user("bob@example.com", "Bob")

    def test_user_is_limited_after_the_allowed_requests(self):
        self.client.force_authenticate(self.alice)
        for _ in range(3):
            self.assertEqual(self.client.get("/api/todos").status_code, 200)

        res = self.client.get("/api/todos")
        self.assertEqual(res.status_code, 429)
        self.assertEqual(res.json()["code"], 429)
        self.assertIn("throttled", res.json()["error"].lower())
        self.assertIn("Retry-After", res.headers)

    def test_limits_are_per_user(self):
        self.client.force_authenticate(self.alice)
        for _ in range(4):
            self.client.get("/api/todos")                      # Alice hits her limit

        self.client.force_authenticate(self.bob)
        self.assertEqual(self.client.get("/api/todos").status_code, 200)   # Bob is unaffected

    def test_anonymous_requests_are_limited_by_ip(self):
        body = {"email": "alice@example.com", "password": "wrong"}
        for _ in range(2):
            self.assertEqual(self.client.post("/api/auth/login", body, format="json").status_code, 401)

        res = self.client.post("/api/auth/login", body, format="json")
        self.assertEqual(res.status_code, 429)


@override_settings(
    CACHES=LOCMEM,
    DEFAULT_THROTTLE_RATES={
        "anon": "100/min",
        "user": "100/min",
        "login": "2/min",
    },
)
class SensitiveEndpointThrottleTests(APITestCase):
    def setUp(self):
        cache.clear()
        patcher = patch.object(
            SimpleRateThrottle,
            "THROTTLE_RATES",
            {"anon": "100/min", "user": "100/min", "login": "2/min"},
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_login_has_a_stricter_endpoint_specific_limit(self):
        payload = {"email": "alice@example.com", "password": "wrong"}
        for _ in range(2):
            self.assertEqual(
                self.client.post("/api/auth/login", payload, format="json").status_code,
                401,
            )

        response = self.client.post("/api/auth/login", payload, format="json")
        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response.headers)