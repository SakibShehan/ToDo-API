from django.test import override_settings
from rest_framework.test import APITestCase

from config.factories import FAST_HASHERS, make_user
from todos.models import Todo
from unittest.mock import patch

from todos.models import Tag
from todos.views import TagDetailView, TodoDetailView

LIST_URL = "/api/todos"


def detail_url(pk):
    return f"/api/todos/{pk}"


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class TodoAPITestCase(APITestCase):
    """Base class: two users, and Alice is logged in by default."""

    def setUp(self):
        self.alice = make_user("alice@example.com", "Alice")
        self.bob = make_user("bob@example.com", "Bob")
        self.client.force_authenticate(self.alice)

    def make_todo(self, title="Todo", user=None, **extra):
        return Todo.objects.create(user=user or self.alice, title=title, **extra)


# ---------- Create ----------

class CreateTodoTests(TodoAPITestCase):
    def test_create_returns_201_and_the_new_todo(self):
        res = self.client.post(LIST_URL, {"title": "Buy milk", "description": "2 liters"}, format="json")

        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(body["title"], "Buy milk")
        self.assertEqual(body["description"], "2 liters")
        self.assertFalse(body["is_completed"])
        for key in ("id", "created_at", "updated_at"):
            self.assertIn(key, body)
        self.assertNotIn("user", body)

    def test_description_is_optional(self):
        res = self.client.post(LIST_URL, {"title": "Buy milk"}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["description"], "")

    def test_todo_belongs_to_the_logged_in_user(self):
        res = self.client.post(LIST_URL, {"title": "Mine"}, format="json")
        self.assertEqual(Todo.objects.get(pk=res.json()["id"]).user, self.alice)

    def test_client_cannot_choose_the_owner(self):
        res = self.client.post(LIST_URL, {"title": "Sneaky", "user": self.bob.pk}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(Todo.objects.get(pk=res.json()["id"]).user, self.alice)

    def test_missing_title_returns_400(self):
        res = self.client.post(LIST_URL, {}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json(), {"error": "title: Title is required.", "code": 400})

    def test_blank_title_returns_400(self):
        res = self.client.post(LIST_URL, {"title": "   "}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json(), {"error": "title: Title cannot be empty.", "code": 400})

    def test_title_length_limit(self):
        self.assertEqual(self.client.post(LIST_URL, {"title": "a" * 255}, format="json").status_code, 201)

        res = self.client.post(LIST_URL, {"title": "a" * 256}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("255", res.json()["error"])

    def test_malformed_json_returns_400(self):
        res = self.client.post(LIST_URL, "{bad json", content_type="application/json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["code"], 400)


# ---------- List: pagination, filter, search, sort ----------

class ListTodoTests(TodoAPITestCase):
    def titles(self, response):
        return [item["title"] for item in response.json()["data"]]

    def test_response_has_data_and_meta(self):
        self.make_todo("One")
        res = self.client.get(LIST_URL)

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(set(body), {"data", "meta"})
        self.assertEqual(
            set(body["meta"]),
            {"total", "page", "limit", "total_pages", "has_next", "has_previous"},
        )
        self.assertEqual(body["meta"]["total"], 1)

    def test_empty_list(self):
        body = self.client.get(LIST_URL).json()
        self.assertEqual(body["data"], [])
        self.assertEqual(body["meta"]["total"], 0)

    def test_newest_first_by_default(self):
        for title in ("first", "second", "third"):
            self.make_todo(title)
        self.assertEqual(self.titles(self.client.get(LIST_URL)), ["third", "second", "first"])

    # --- pagination ---

    def test_default_page_size_is_10(self):
        for i in range(15):
            self.make_todo(f"Task {i + 1:02d}")
        body = self.client.get(LIST_URL).json()

        self.assertEqual(len(body["data"]), 10)
        self.assertEqual(body["meta"]["limit"], 10)
        self.assertEqual(body["meta"]["total"], 15)

    def test_second_page_of_five(self):
        for i in range(15):
            self.make_todo(f"Task {i + 1:02d}")
        res = self.client.get(LIST_URL, {"page": 2, "limit": 5})

        self.assertEqual(self.titles(res), ["Task 10", "Task 09", "Task 08", "Task 07", "Task 06"])
        self.assertEqual(
            res.json()["meta"],
            {"total": 15, "page": 2, "limit": 5, "total_pages": 3, "has_next": True, "has_previous": True},
        )

    def test_limit_is_capped_at_100(self):
        self.make_todo("One")
        res = self.client.get(LIST_URL, {"limit": 500})
        self.assertEqual(res.json()["meta"]["limit"], 100)

    def test_page_out_of_range_returns_404(self):
        self.make_todo("One")
        res = self.client.get(LIST_URL, {"page": 99})
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json()["code"], 404)
        self.assertIn("Invalid page", res.json()["error"])

    # --- status filter ---

    def test_filter_by_status(self):
        self.make_todo("Done task", is_completed=True)
        self.make_todo("Open task", is_completed=False)

        completed = self.client.get(LIST_URL, {"status": "completed"})
        pending = self.client.get(LIST_URL, {"status": "pending"})

        self.assertEqual(self.titles(completed), ["Done task"])
        self.assertEqual(self.titles(pending), ["Open task"])
        self.assertEqual(completed.json()["meta"]["total"], 1)

    def test_invalid_status_returns_400(self):
        res = self.client.get(LIST_URL, {"status": "done"})
        self.assertEqual(res.status_code, 400)
        self.assertIn("status", res.json()["error"])

    # --- search ---

    def test_search_is_case_insensitive_and_partial(self):
        self.make_todo("Buy Groceries")
        self.make_todo("groceries list")
        self.make_todo("Call mom")

        res = self.client.get(LIST_URL, {"search": "GROC"})
        self.assertCountEqual(self.titles(res), ["Buy Groceries", "groceries list"])

    def test_search_with_no_match(self):
        self.make_todo("Call mom")
        body = self.client.get(LIST_URL, {"search": "zzz"}).json()
        self.assertEqual(body["data"], [])
        self.assertEqual(body["meta"]["total"], 0)

    # --- sorting ---

    def test_sort_by_title(self):
        for title in ("banana", "apple", "cherry"):
            self.make_todo(title)

        asc = self.client.get(LIST_URL, {"sort_by": "title", "order": "asc"})
        desc = self.client.get(LIST_URL, {"sort_by": "title", "order": "desc"})

        self.assertEqual(self.titles(asc), ["apple", "banana", "cherry"])
        self.assertEqual(self.titles(desc), ["cherry", "banana", "apple"])

    def test_sort_by_created_at_ascending(self):
        for title in ("banana", "apple", "cherry"):
            self.make_todo(title)
        res = self.client.get(LIST_URL, {"sort_by": "created_at", "order": "asc"})
        self.assertEqual(self.titles(res), ["banana", "apple", "cherry"])

    def test_invalid_sort_values_return_400(self):
        bad_sort = self.client.get(LIST_URL, {"sort_by": "description"})
        bad_order = self.client.get(LIST_URL, {"order": "up"})

        self.assertEqual(bad_sort.status_code, 400)
        self.assertIn("sort_by", bad_sort.json()["error"])
        self.assertEqual(bad_order.status_code, 400)
        self.assertIn("order", bad_order.json()["error"])

    # --- everything together ---

    def test_filters_search_sort_and_pagination_work_together(self):
        for i in range(1, 7):
            self.make_todo(f"Task {i}", is_completed=(i % 2 == 0))
        self.make_todo("Other", is_completed=True)          # completed, but doesn't match the search

        res = self.client.get(
            LIST_URL,
            {"search": "task", "status": "completed", "sort_by": "title", "order": "asc", "limit": 2, "page": 1},
        )

        self.assertEqual(self.titles(res), ["Task 2", "Task 4"])
        self.assertEqual(res.json()["meta"]["total"], 3)
        self.assertEqual(res.json()["meta"]["total_pages"], 2)


# ---------- Read, update, delete one todo ----------

class DetailTodoTests(TodoAPITestCase):
    def test_get_returns_the_todo(self):
        todo = self.make_todo("Buy milk", description="2 liters")
        res = self.client.get(detail_url(todo.pk))

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["id"], todo.pk)
        self.assertEqual(body["title"], "Buy milk")
        self.assertEqual(body["description"], "2 liters")

    def test_get_missing_todo_returns_404(self):
        res = self.client.get(detail_url(9999))
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json()["code"], 404)
        self.assertIn("error", res.json())

    def test_put_updates_only_the_sent_fields(self):
        todo = self.make_todo("Buy milk", description="2 liters")
        res = self.client.put(detail_url(todo.pk), {"is_completed": True}, format="json")

        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["is_completed"])
        self.assertEqual(res.json()["title"], "Buy milk")
        todo.refresh_from_db()
        self.assertTrue(todo.is_completed)
        self.assertEqual(todo.description, "2 liters")

    def test_put_updates_title_and_description(self):
        todo = self.make_todo("Old title")
        res = self.client.put(detail_url(todo.pk), {"title": "New title", "description": "New"}, format="json")

        self.assertEqual(res.status_code, 200)
        todo.refresh_from_db()
        self.assertEqual(todo.title, "New title")
        self.assertEqual(todo.description, "New")

    def test_patch_also_works(self):
        todo = self.make_todo("Buy milk")
        res = self.client.patch(detail_url(todo.pk), {"is_completed": True}, format="json")
        self.assertEqual(res.status_code, 200)

    def test_update_with_blank_title_returns_400(self):
        todo = self.make_todo("Buy milk")
        res = self.client.put(detail_url(todo.pk), {"title": ""}, format="json")

        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["code"], 400)
        todo.refresh_from_db()
        self.assertEqual(todo.title, "Buy milk")

    def test_delete_returns_204_and_removes_the_todo(self):
        todo = self.make_todo("Buy milk")
        res = self.client.delete(detail_url(todo.pk))

        self.assertEqual(res.status_code, 204)
        self.assertEqual(res.content, b"")
        self.assertFalse(Todo.objects.filter(pk=todo.pk).exists())
        self.assertEqual(self.client.get(detail_url(todo.pk)).status_code, 404)


# ---------- Users only see their own todos (P4.4) ----------

class UserIsolationTests(TodoAPITestCase):
    def setUp(self):
        super().setUp()
        self.bobs_todo = self.make_todo("Bob private", user=self.bob)

    def test_list_only_contains_own_todos(self):
        self.make_todo("Alice todo")
        res = self.client.get(LIST_URL)

        self.assertEqual([t["title"] for t in res.json()["data"]], ["Alice todo"])
        self.assertEqual(res.json()["meta"]["total"], 1)

    def test_cannot_read_someone_elses_todo(self):
        self.assertEqual(self.client.get(detail_url(self.bobs_todo.pk)).status_code, 404)

    def test_cannot_update_someone_elses_todo(self):
        res = self.client.put(detail_url(self.bobs_todo.pk), {"title": "hacked"}, format="json")
        self.assertEqual(res.status_code, 404)
        self.bobs_todo.refresh_from_db()
        self.assertEqual(self.bobs_todo.title, "Bob private")

    def test_cannot_delete_someone_elses_todo(self):
        self.assertEqual(self.client.delete(detail_url(self.bobs_todo.pk)).status_code, 404)
        self.assertTrue(Todo.objects.filter(pk=self.bobs_todo.pk).exists())

    def test_owner_still_has_access(self):
        self.client.force_authenticate(self.bob)
        self.assertEqual(self.client.get(detail_url(self.bobs_todo.pk)).status_code, 200)


# ---------- Authentication required (P4.3) and error format (P2.2) ----------

class AuthRequiredTests(TodoAPITestCase):
    def test_every_todo_endpoint_requires_a_token(self):
        todo = self.make_todo("Mine")
        self.client.force_authenticate(user=None)           # log out

        cases = [
            ("get", LIST_URL),
            ("post", LIST_URL),
            ("get", detail_url(todo.pk)),
            ("put", detail_url(todo.pk)),
            ("delete", detail_url(todo.pk)),
        ]
        for method, url in cases:
            with self.subTest(method=method, url=url):
                res = getattr(self.client, method)(url, {}, format="json")
                self.assertEqual(res.status_code, 401)
                self.assertEqual(
                    res.json(),
                    {"error": "Authentication credentials were not provided.", "code": 401},
                )


class ErrorFormatTests(TodoAPITestCase):
    def test_all_errors_use_the_same_shape(self):
        todo = self.make_todo("Mine")
        cases = [
            (400, self.client.post(LIST_URL, {"title": ""}, format="json")),
            (404, self.client.get(detail_url(9999))),
            (405, self.client.delete(LIST_URL)),
            (404, self.client.get(LIST_URL, {"page": 99})),
        ]
        for expected_status, res in cases:
            with self.subTest(status=expected_status):
                self.assertEqual(res.status_code, expected_status)
                body = res.json()
                self.assertEqual(set(body), {"error", "code"})
                self.assertEqual(body["code"], expected_status)
                self.assertIsInstance(body["error"], str)

    def test_unknown_url_returns_json_404(self):
        res = self.client.get("/api/nothing-here")
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json(), {"error": "Resource not found", "code": 404})

class OwnershipSafetyNetTests(TodoAPITestCase):
    """If the queryset ever stops being scoped, the object permission must still block access."""

    def test_todo_is_protected_even_if_the_queryset_is_not_scoped(self):
        bobs = self.make_todo("Bob private", user=self.bob)
        with patch.object(TodoDetailView, "get_queryset", lambda self: Todo.objects.all()):
            self.assertEqual(self.client.get(detail_url(bobs.pk)).status_code, 403)
            self.assertEqual(
                self.client.put(detail_url(bobs.pk), {"title": "x"}, format="json").status_code, 403
            )
            self.assertEqual(self.client.delete(detail_url(bobs.pk)).status_code, 403)
        bobs.refresh_from_db()
        self.assertEqual(bobs.title, "Bob private")

    def test_tag_is_protected_even_if_the_queryset_is_not_scoped(self):
        bobs_tag = Tag.objects.create(user=self.bob, name="bobs")
        with patch.object(TagDetailView, "get_queryset", lambda self: Tag.objects.all()):
            self.assertEqual(self.client.get(f"/api/tags/{bobs_tag.pk}").status_code, 403)
            self.assertEqual(self.client.delete(f"/api/tags/{bobs_tag.pk}").status_code, 403)
        self.assertTrue(Tag.objects.filter(pk=bobs_tag.pk).exists())

    def test_tags_cannot_be_read_or_renamed_by_another_user(self):
        bobs_tag = Tag.objects.create(user=self.bob, name="bobs")
        self.assertEqual(self.client.get(f"/api/tags/{bobs_tag.pk}").status_code, 404)
        res = self.client.put(f"/api/tags/{bobs_tag.pk}", {"name": "hacked"}, format="json")
        self.assertEqual(res.status_code, 404)
        bobs_tag.refresh_from_db()
        self.assertEqual(bobs_tag.name, "bobs")