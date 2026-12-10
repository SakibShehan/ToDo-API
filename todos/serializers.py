from rest_framework import serializers

from .models import Tag, Todo


class TagNamesField(serializers.ListField):
    """Tags go in and out as a list of names, for example ["work", "urgent"]."""

    child = serializers.CharField(max_length=50)

    def get_attribute(self, instance):
        return [tag.name for tag in instance.tags.all()]


class TodoSerializer(serializers.ModelSerializer):
    title = serializers.CharField(
        max_length=255,
        error_messages={
            "required": "Title is required.",
            "blank": "Title cannot be empty.",
            "null": "Title cannot be null.",
            "max_length": "Title must be at most 255 characters.",
        },
    )
    tags = TagNamesField(required=False, max_length=10)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = Todo
        fields = [
            "id", "title", "description", "is_completed",
            "priority", "due_date", "is_overdue", "tags",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        extra_kwargs = {
            "priority": {
                "error_messages": {"invalid_choice": "Priority must be 1 (low), 2 (medium) or 3 (high)."}
            },
        }

        
    def validate_tags(self, names):
        cleaned = []
        for name in names:
            name = name.strip().lower()
            if name and name not in cleaned:
                cleaned.append(name)
        return cleaned

    def create(self, validated_data):
        tag_names = validated_data.pop("tags", None)
        todo = super().create(validated_data)
        if tag_names is not None:
            self._set_tags(todo, tag_names)
        return todo

    def update(self, instance, validated_data):
        tag_names = validated_data.pop("tags", None)
        todo = super().update(instance, validated_data)
        if tag_names is not None:
            self._set_tags(todo, tag_names)
        return todo

    def _set_tags(self, todo, names):
        tags = [Tag.objects.get_or_create(user=todo.user, name=name)[0] for name in names]
        todo.tags.set(tags)


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name"]

    def validate_name(self, value):
        name = value.strip().lower()
        if not name:
            raise serializers.ValidationError("Tag name cannot be empty.")
        others = Tag.objects.filter(user=self.context["request"].user, name=name)
        if self.instance:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise serializers.ValidationError("Tag already exists.")
        return name