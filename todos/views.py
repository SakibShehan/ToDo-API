
from rest_framework import generics
from rest_framework.exceptions import ValidationError

from .models import Tag, Todo
from .pagination import TodoPagination
from .serializers import TagSerializer, TodoSerializer


ALLOWED_SORT_FIELDS = ("created_at", "title")


class TodoListCreateView(generics.ListCreateAPIView):
    serializer_class = TodoSerializer
    pagination_class = TodoPagination

    def get_queryset(self):
        params = self.request.query_params

        # Only this user's todos
        queryset = Todo.objects.filter(
            user=self.request.user
        ).prefetch_related("tags")

        # Filter by status
        status_param = params.get("status")
        if status_param:
            status_param = status_param.lower()

            if status_param == "completed":
                queryset = queryset.filter(is_completed=True)
            elif status_param == "pending":
                queryset = queryset.filter(is_completed=False)
            else:
                raise ValidationError({
                    "status": "Must be 'completed' or 'pending'."
                })

        # Filter by tag
        tag = params.get("tag", "").strip().lower()
        if tag:
            queryset = queryset.filter(tags__name=tag)

        # Search by title (case-insensitive partial match)
        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(title__icontains=search)

        # Sorting
        sort_by = params.get("sort_by", "created_at")
        order = params.get("order", "desc").lower()

        if sort_by not in ALLOWED_SORT_FIELDS:
            raise ValidationError({
                "sort_by": "Must be 'created_at' or 'title'."
            })

        if order not in ("asc", "desc"):
            raise ValidationError({
                "order": "Must be 'asc' or 'desc'."
            })

        prefix = "" if order == "asc" else "-"
        return queryset.order_by(f"{prefix}{sort_by}", f"{prefix}id")

    def perform_create(self, serializer):
        # The owner comes from the token, never from the request body
        serializer.save(user=self.request.user)


class TodoDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TodoSerializer

    def get_queryset(self):
        # Someone else's todo simply doesn't exist for you -> 404
        return Todo.objects.filter(
            user=self.request.user
        ).prefetch_related("tags")

    def put(self, request, *args, **kwargs):
        return self.partial_update(request, *args, **kwargs)


class TagListCreateView(generics.ListCreateAPIView):
    serializer_class = TagSerializer
    pagination_class = TodoPagination

    def get_queryset(self):
        return Tag.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class TagDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TagSerializer

    def get_queryset(self):
        return Tag.objects.filter(user=self.request.user)
