from django.test import TestCase, override_settings

from config.factories import FAST_HASHERS, make_user
from todos.models import Todo


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class TodoModelTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_defaults(self):
        todo = Todo.objects.create(user=self.user, title="Buy milk")
        self.assertEqual(todo.description, "")
        self.assertFalse(todo.is_completed)
        self.assertIsNotNone(todo.created_at)
        self.assertIsNotNone(todo.updated_at)

    def test_str_returns_title(self):
        todo = Todo.objects.create(user=self.user, title="Buy milk")
        self.assertEqual(str(todo), "Buy milk")

    def test_updated_at_changes_on_save(self):
        todo = Todo.objects.create(user=self.user, title="Buy milk")
        first_updated = todo.updated_at
        todo.title = "Buy bread"
        todo.save()
        todo.refresh_from_db()
        self.assertGreater(todo.updated_at, first_updated)

    def test_default_ordering_is_newest_first(self):
        first = Todo.objects.create(user=self.user, title="first")
        second = Todo.objects.create(user=self.user, title="second")
        self.assertEqual(list(Todo.objects.all()), [second, first])

    def test_deleting_a_user_deletes_their_todos(self):
        Todo.objects.create(user=self.user, title="Buy milk")
        self.user.delete()
        self.assertEqual(Todo.objects.count(), 0)