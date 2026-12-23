from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase, override_settings
from django.urls import reverse

from config.factories import FAST_HASHERS, TEST_PASSWORD, make_admin, make_staff, make_user

User = get_user_model()


def grant(user, *codenames):
    user.user_permissions.add(*Permission.objects.filter(codename__in=codenames))


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class AdminPrivilegeEscalationTests(TestCase):
    def setUp(self):
        self.superuser = make_admin("admin@example.com")
        self.staff = make_staff("staff@example.com")
        grant(self.staff, "view_user", "change_user")
        self.alice = make_user("alice@example.com", "Alice")
        self.client.force_login(self.staff)
        self.changelist = reverse("admin:auth_user_changelist")

    def test_staff_cannot_see_superusers(self):
        res = self.client.get(self.changelist)
        names = [user.username for user in res.context["cl"].result_list]
        self.assertNotIn("admin@example.com", names)
        self.assertIn("alice@example.com", names)

    def test_staff_cannot_open_a_superuser_page(self):
        res = self.client.get(reverse("admin:auth_user_change", args=[self.superuser.pk]))
        self.assertNotEqual(res.status_code, 200)

    def test_staff_cannot_reset_a_superuser_password(self):
        url = reverse("admin:auth_user_password_change", args=[self.superuser.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

        res = self.client.post(url, {"password1": "N3w-Passw0rd-xyz", "password2": "N3w-Passw0rd-xyz"})
        self.assertEqual(res.status_code, 404)
        self.superuser.refresh_from_db()
        self.assertTrue(self.superuser.check_password(TEST_PASSWORD))

    def test_staff_cannot_deactivate_a_superuser_with_the_bulk_action(self):
        self.client.post(
            self.changelist,
            {"action": "deactivate_users", "_selected_action": [self.superuser.pk], "index": 0},
        )
        self.superuser.refresh_from_db()
        self.assertTrue(self.superuser.is_active)

    def test_staff_cannot_grant_privileges_to_a_user(self):
        group = Group.objects.create(name="Powerful")
        res = self.client.post(
            reverse("admin:auth_user_change", args=[self.alice.pk]),
            {
                "username": "alice@example.com",
                "first_name": "Alicia",              # allowed change: proves the form was accepted
                "last_name": "",
                "email": "alice@example.com",
                "is_active": "on",
                "is_staff": "on",                    # forbidden changes below
                "is_superuser": "on",
                "groups": [group.pk],
            },
        )
        self.assertEqual(res.status_code, 302)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.first_name, "Alicia")
        self.assertFalse(self.alice.is_staff)
        self.assertFalse(self.alice.is_superuser)
        self.assertFalse(self.alice.groups.exists())

    def test_privilege_fields_are_editable_only_by_superusers(self):
        url = reverse("admin:auth_user_change", args=[self.alice.pk])
        self.assertNotContains(self.client.get(url), 'name="is_staff"')

        self.client.force_login(self.superuser)
        self.assertContains(self.client.get(url), 'name="is_staff"')