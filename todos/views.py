from django.shortcuts import render

from rest_framework import generics

from .models import Todo
from .serializers import TodoSerializer


class TodoListCreateView(generics.CreateAPIView):
    queryset = Todo.objects.all()
    serializer_class = TodoSerializer
