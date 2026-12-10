from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from config.factories import FAST_HASHERS, make_user
from todos.models import Todo
from todos.tests.test_api import LIST_URL, TodoAPITestCase

TODAY = timezone.localdate()


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class DueDateModelTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def make(self, **fields):
        return Todo.objects.create(user=self.user, title="x", **fields)

    def test_defaults(self):
        todo = self.make()
        self.assertEqual(todo.priority, 2)
        self.assertIsNone(todo.due_date)

    def test_is_overdue(self):
        self.assertTrue(self.make(due_date=TODAY - timedelta(days=1)).is_overdue)
        self.assertFalse(self.make(due_date=TODAY).is_overdue)                       # due today is not overdue
        self.assertFalse(self.make(due_date=TODAY + timedelta(days=1)).is_overdue)
        self.assertFalse(self.make().is_overdue)                                     # no due date
        self.assertFalse(self.make(due_date=TODAY - timedelta(days=1), is_completed=True).is_overdue)


class DueDatePriorityAPITests(TodoAPITestCase):
    def titles(self, **params):
        return [t["title"] for t in self.client.get(LIST_URL, params).json()["data"]]

    def test_create_with_due_date_and_priority(self):
        res = self.client.post(
            LIST_URL, {"title": "Pay rent", "priority": 3, "due_date": "2030-01-31"}, format="json"
        )
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(body["priority"], 3)
        self.assertEqual(body["due_date"], "2030-01-31")
        self.assertFalse(body["is_overdue"])

    def test_defaults_when_not_sent(self):
        body = self.client.post(LIST_URL, {"title": "x"}, format="json").json()
        self.assertEqual(body["priority"], 2)
        self.assertIsNone(body["due_date"])

    def test_invalid_priority_and_date_return_400(self):
        bad_priority = self.client.post(LIST_URL, {"title": "x", "priority": 9}, format="json")
        bad_date = self.client.post(LIST_URL, {"title": "x", "due_date": "tomorrow"}, format="json")

        self.assertEqual(bad_priority.status_code, 400)
        self.assertIn("Priority must be", bad_priority.json()["error"])
        self.assertEqual(bad_date.status_code, 400)
        self.assertIn("due_date", bad_date.json()["error"])

    def test_due_date_can_be_cleared(self):
        todo = self.make_todo("x", due_date=TODAY)
        res = self.client.put(f"{LIST_URL}/{todo.pk}", {"due_date": None}, format="json")
        self.assertIsNone(res.json()["due_date"])

    def test_sort_by_priority(self):
        self.make_todo("low", priority=1)
        self.make_todo("high", priority=3)
        self.make_todo("medium", priority=2)

        self.assertEqual(self.titles(sort_by="priority", order="desc"), ["high", "medium", "low"])
        self.assertEqual(self.titles(sort_by="priority", order="asc"), ["low", "medium", "high"])

    def test_sort_by_due_date_puts_missing_dates_last(self):
        self.make_todo("later", due_date=TODAY + timedelta(days=5))
        self.make_todo("none")
        self.make_todo("soon", due_date=TODAY + timedelta(days=1))

        self.assertEqual(self.titles(sort_by="due_date", order="asc"), ["soon", "later", "none"])
        self.assertEqual(self.titles(sort_by="due_date", order="desc"), ["later", "soon", "none"])

    def test_filter_by_priority(self):
        self.make_todo("low", priority=1)
        self.make_todo("high", priority=3)
        self.assertEqual(self.titles(priority=3), ["high"])
        self.assertEqual(self.client.get(LIST_URL, {"priority": 7}).status_code, 400)

    def test_filter_overdue(self):
        self.make_todo("overdue", due_date=TODAY - timedelta(days=2))
        self.make_todo("done late", due_date=TODAY - timedelta(days=2), is_completed=True)
        self.make_todo("future", due_date=TODAY + timedelta(days=2))
        self.make_todo("no date")

        res = self.client.get(LIST_URL, {"overdue": "true"})
        self.assertEqual([t["title"] for t in res.json()["data"]], ["overdue"])
        self.assertTrue(res.json()["data"][0]["is_overdue"])
        self.assertEqual(self.client.get(LIST_URL, {"overdue": "maybe"}).status_code, 400)