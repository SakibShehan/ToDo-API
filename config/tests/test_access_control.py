from django.test import SimpleTestCase
from django.urls import get_resolver
from rest_framework.permissions import IsAdminUser, IsAuthenticated

# The ONLY API routes allowed to work without a token
PUBLIC_ROUTES = (
    "api/auth/register",
    "api/auth/login",
    "api/auth/refresh",
    "api/auth/password-reset",
)


def iter_routes(patterns, prefix=""):
    for pattern in patterns:
        route = prefix + str(pattern.pattern)
        if hasattr(pattern, "url_patterns"):          # an include(): look inside it
            yield from iter_routes(pattern.url_patterns, route)
        else:
            yield route, pattern.callback


class DenyByDefaultTests(SimpleTestCase):
    def test_every_api_route_requires_authentication_unless_public(self):
        checked = 0
        for route, callback in iter_routes(get_resolver().url_patterns):
            if not route.startswith("api/"):
                continue
            checked += 1

            view_class = getattr(callback, "cls", None)
            self.assertIsNotNone(view_class, f"{route} is not a DRF view")
            if route.startswith(PUBLIC_ROUTES):
                continue

            protected = any(
                issubclass(permission, (IsAuthenticated, IsAdminUser))
                for permission in view_class.permission_classes
            )
            self.assertTrue(protected, f"{route} does not require authentication")

        self.assertGreater(checked, 0)