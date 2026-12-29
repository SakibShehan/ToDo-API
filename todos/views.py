from django.db.models import F
from django.utils import timezone
from rest_framework import generics
from rest_framework.exceptions import ValidationError

from .models import Priority, Tag, Todo
from .pagination import TodoPagination
from .serializers import TagSerializer, TodoSerializer
from rest_framework.permissions import IsAuthenticated

from .permissions import IsOwner

ALLOWED_SORT_FIELDS = ("created_at", "title", "priority", "due_date")


class TodoListCreateView(generics.ListCreateAPIView):
    serializer_class = TodoSerializer
    pagination_class = TodoPagination

    def get_queryset(self):
        params = self.request.query_params
        queryset = Todo.objects.filter(user=self.request.user).prefetch_related("tags")

        # Filter by status
        status_param = params.get("status")
        if status_param:
            status_param = status_param.lower()
            if status_param == "completed":
                queryset = queryset.filter(is_completed=True)
            elif status_param == "pending":
                queryset = queryset.filter(is_completed=False)
            else:
                raise ValidationError({"status": "Must be 'completed' or 'pending'."})

        # Filter by priority
        priority = params.get("priority")
        if priority:
            if priority not in [str(value) for value in Priority.values]:
                raise ValidationError({"priority": "Must be 1 (low), 2 (medium) or 3 (high)."})
            queryset = queryset.filter(priority=int(priority))

        # Filter overdue (due before today and not completed)
        overdue = params.get("overdue")
        if overdue:
            if overdue.lower() != "true":
                raise ValidationError({"overdue": "Only 'true' is supported."})
            queryset = queryset.filter(due_date__lt=timezone.localdate(), is_completed=False)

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
            raise ValidationError({"sort_by": f"Must be one of: {', '.join(ALLOWED_SORT_FIELDS)}."})
        if order not in ("asc", "desc"):
            raise ValidationError({"order": "Must be 'asc' or 'desc'."})

        if order == "asc":
            expression, tie_breaker = F(sort_by).asc(nulls_last=True), "id"
        else:
            expression, tie_breaker = F(sort_by).desc(nulls_last=True), "-id"
        # "id" is a tie-breaker so pages stay stable when many rows share the same value
        return queryset.order_by(expression, tie_breaker)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class TodoDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAuthenticated, IsOwner]  
    serializer_class = TodoSerializer

    def get_queryset(self):
        return Todo.objects.filter(user=self.request.user).prefetch_related("tags")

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
    permission_classes = [IsAuthenticated, IsOwner]
    serializer_class = TagSerializer

    def get_queryset(self):
        return Tag.objects.filter(user=self.request.user)