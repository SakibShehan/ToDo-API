from django.shortcuts import render

from rest_framework import generics

from .models import Todo
from .serializers import TodoSerializer


class TodoListCreateView(generics.ListCreateAPIView):
    queryset = Todo.objects.all()
    serializer_class = TodoSerializer

class TodoDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Todo.objects.all()
    serializer_class = TodoSerializer

    def put(self, request, *args, **kwargs):
        # Treat PUT as a partial update so clients can send only the fields they change
        return self.partial_update(request, *args, **kwargs)
