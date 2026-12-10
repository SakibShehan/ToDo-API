
from django.urls import path

from . import views

urlpatterns = [
    path("todos", views.TodoListCreateView.as_view(), name="todo-list-create"),
    path("todos/<int:pk>", views.TodoDetailView.as_view(), name="todo-detail"),
    path("tags", views.TagListCreateView.as_view(), name="tag-list-create"),
    path("tags/<int:pk>", views.TagDetailView.as_view(), name="tag-detail"),
]