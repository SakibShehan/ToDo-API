from django.db import models


class Todo(models.Model):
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