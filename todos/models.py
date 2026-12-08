from django.db import models
from django.conf import settings




class Todo(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,       # points to whatever user model the project uses
        on_delete=models.CASCADE,       # deleting a user deletes their todos
        related_name="todos",           # user.todos.all()
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    is_completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)   # set once on creation
    updated_at = models.DateTimeField(auto_now=True)       # refreshed on every save

    class Meta:
        db_table = "todos"                
        ordering = ["-created_at"]         

    def __str__(self):
        return self.title