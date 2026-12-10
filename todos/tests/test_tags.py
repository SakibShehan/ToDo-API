from todos.models import Tag
from todos.tests.test_api import LIST_URL, TodoAPITestCase, detail_url

TAGS_URL = "/api/tags"


class TodoTagsTests(TodoAPITestCase):
    def test_create_with_tags(self):
        res = self.client.post(LIST_URL, {"title": "Ship it", "tags": ["Work", "urgent"]}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["tags"], ["urgent", "work"])

    def test_names_are_lowercased_and_deduplicated(self):
        res = self.client.post(LIST_URL, {"title": "x", "tags": ["Work", " work ", "HOME"]}, format="json")
        self.assertEqual(res.json()["tags"], ["home", "work"])
        self.assertEqual(Tag.objects.filter(user=self.alice).count(), 2)

    def test_existing_tags_are_reused(self):
        self.client.post(LIST_URL, {"title": "a", "tags": ["work"]}, format="json")
        self.client.post(LIST_URL, {"title": "b", "tags": ["work"]}, format="json")
        self.assertEqual(Tag.objects.filter(user=self.alice, name="work").count(), 1)

    def test_todo_without_tags_has_an_empty_list(self):
        res = self.client.post(LIST_URL, {"title": "x"}, format="json")
        self.assertEqual(res.json()["tags"], [])

    def test_update_replaces_keeps_and_clears_tags(self):
        todo = self.make_todo("x")
        self.client.put(detail_url(todo.pk), {"tags": ["a", "b"]}, format="json")

        res = self.client.put(detail_url(todo.pk), {"tags": ["c"]}, format="json")
        self.assertEqual(res.json()["tags"], ["c"])

        res = self.client.put(detail_url(todo.pk), {"title": "renamed"}, format="json")
        self.assertEqual(res.json()["tags"], ["c"])            # no "tags" key, so unchanged

        res = self.client.put(detail_url(todo.pk), {"tags": []}, format="json")
        self.assertEqual(res.json()["tags"], [])

    def test_invalid_tags_return_400(self):
        too_many = self.client.post(LIST_URL, {"title": "x", "tags": [f"t{i}" for i in range(11)]}, format="json")
        blank = self.client.post(LIST_URL, {"title": "x", "tags": ["  "]}, format="json")
        self.assertEqual(too_many.status_code, 400)
        self.assertEqual(blank.status_code, 400)

    def test_filter_by_tag(self):
        self.client.post(LIST_URL, {"title": "Work item", "tags": ["work"]}, format="json")
        self.client.post(LIST_URL, {"title": "Home item", "tags": ["home"]}, format="json")

        res = self.client.get(LIST_URL, {"tag": "WORK"})
        self.assertEqual([t["title"] for t in res.json()["data"]], ["Work item"])
        self.assertEqual(res.json()["meta"]["total"], 1)

    def test_tags_are_private_to_each_user(self):
        self.client.post(LIST_URL, {"title": "Alice", "tags": ["work"]}, format="json")
        self.client.force_authenticate(self.bob)
        self.client.post(LIST_URL, {"title": "Bob", "tags": ["work"]}, format="json")

        self.assertEqual(Tag.objects.filter(name="work").count(), 2)       # one per user
        res = self.client.get(LIST_URL, {"tag": "work"})
        self.assertEqual([t["title"] for t in res.json()["data"]], ["Bob"])


class TagEndpointTests(TodoAPITestCase):
    def test_create_and_list(self):
        res = self.client.post(TAGS_URL, {"name": "Work"}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["name"], "work")

        listing = self.client.get(TAGS_URL).json()
        self.assertEqual([t["name"] for t in listing["data"]], ["work"])

    def test_duplicate_tag_returns_400(self):
        self.client.post(TAGS_URL, {"name": "work"}, format="json")
        res = self.client.post(TAGS_URL, {"name": "WORK"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("already exists", res.json()["error"])

    def test_list_only_contains_own_tags(self):
        Tag.objects.create(user=self.bob, name="bobs")
        self.assertEqual(self.client.get(TAGS_URL).json()["data"], [])

    def test_cannot_touch_someone_elses_tag(self):
        tag = Tag.objects.create(user=self.bob, name="bobs")
        self.assertEqual(self.client.delete(f"{TAGS_URL}/{tag.pk}").status_code, 404)
        self.assertTrue(Tag.objects.filter(pk=tag.pk).exists())

    def test_deleting_a_tag_removes_it_from_todos(self):
        res = self.client.post(LIST_URL, {"title": "x", "tags": ["work"]}, format="json")
        tag = Tag.objects.get(user=self.alice, name="work")

        self.assertEqual(self.client.delete(f"{TAGS_URL}/{tag.pk}").status_code, 204)
        self.assertEqual(self.client.get(detail_url(res.json()["id"])).json()["tags"], [])