from rest_framework import serializers

from .models import Todo


class TodoSerializer(serializers.ModelSerializer):

    # Declared explicitly so we control the rules and the messages
    title = serializers.CharField(
        max_length=255,
        error_messages={
            "required": "Title is required.",
            "blank": "Title cannot be empty.",
            "null": "Title cannot be null.",
            "max_length": "Title must be at most 255 characters.",
        },
    )
    class Meta:
        model = Todo
        fields = ["id", "title", "description", "is_completed", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]   # the client can't set these