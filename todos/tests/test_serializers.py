from django.test import SimpleTestCase

from todos.serializers import TodoSerializer


class TodoSerializerTests(SimpleTestCase):
    def test_valid_data(self):
        serializer = TodoSerializer(data={"title": "Buy milk", "description": "2 liters"})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_description_is_optional(self):
        serializer = TodoSerializer(data={"title": "Buy milk"})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_title_is_required(self):
        serializer = TodoSerializer(data={})
        self.assertFalse(serializer.is_valid())
        self.assertEqual(serializer.errors["title"][0], "Title is required.")

    def test_empty_title_is_rejected(self):
        serializer = TodoSerializer(data={"title": ""})
        self.assertFalse(serializer.is_valid())
        self.assertEqual(serializer.errors["title"][0], "Title cannot be empty.")

    def test_whitespace_only_title_is_rejected(self):
        serializer = TodoSerializer(data={"title": "     "})
        self.assertFalse(serializer.is_valid())
        self.assertEqual(serializer.errors["title"][0], "Title cannot be empty.")

    def test_null_title_is_rejected(self):
        serializer = TodoSerializer(data={"title": None})
        self.assertFalse(serializer.is_valid())
        self.assertEqual(serializer.errors["title"][0], "Title cannot be null.")

    def test_title_length_boundary(self):
        self.assertTrue(TodoSerializer(data={"title": "a" * 255}).is_valid())

        too_long = TodoSerializer(data={"title": "a" * 256})
        self.assertFalse(too_long.is_valid())
        self.assertEqual(too_long.errors["title"][0], "Title must be at most 255 characters.")

    def test_read_only_fields_are_ignored(self):
        serializer = TodoSerializer(
            data={"title": "x", "id": 99, "created_at": "2020-01-01T00:00:00Z", "user": 5}
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        for field in ("id", "created_at", "updated_at", "user"):
            self.assertNotIn(field, serializer.validated_data)

    def test_partial_update_does_not_require_title(self):
        serializer = TodoSerializer(data={"is_completed": True}, partial=True)
        self.assertTrue(serializer.is_valid(), serializer.errors)