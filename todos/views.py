from rest_framework import generics
from rest_framework.exceptions import ValidationError

from .models import Todo
from .pagination import TodoPagination
from .serializers import TodoSerializer

ALLOWED_SORT_FIELDS = ("created_at", "title")


class TodoListCreateView(generics.ListCreateAPIView):
    serializer_class = TodoSerializer
    pagination_class = TodoPagination

    def get_queryset(self):
        params = self.request.query_params
        queryset = Todo.objects.all()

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
 

        # searchuing 
        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(title__icontains=search)
# Sort by field and order
        sort_by = params.get("sort_by", "created_at")
        order = params.get("order", "desc").lower()

        if sort_by not in ALLOWED_SORT_FIELDS:
            raise ValidationError({"sort_by": "Must be 'created_at' or 'title'."})
        if order not in ("asc", "desc"):
            raise ValidationError({"order": "Must be 'asc' or 'desc'."})

        prefix = "" if order == "asc" else "-"
        # "id" is a tie-breaker so pages stay stable when many rows share the same value
        return queryset.order_by(f"{prefix}{sort_by}", f"{prefix}id")


class TodoDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Todo.objects.all()
    serializer_class = TodoSerializer

    def put(self, request, *args, **kwargs):
        # Treat PUT as a partial update so clients can send only the fields they change
        return self.partial_update(request, *args, **kwargs)