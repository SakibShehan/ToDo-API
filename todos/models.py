from django.db import models
from django.conf import settings
from django.utils import timezone


class Priority(models.IntegerChoices):
    LOW = 1, "Low"
    MEDIUM = 2, "Medium"
    HIGH = 3, "High"


class Tag(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tags",
    )
    name = models.CharField(max_length=50)

    class Meta:
        db_table = "tags"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["user", "name"], name="unique_tag_per_user"),
        ]

    def __str__(self):
        return self.name

class Todo(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,       # points to whatever user model the project uses
        on_delete=models.CASCADE,       # deleting a user deletes their todos
        related_name="todos",           # user.todos.all()
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    is_completed = models.BooleanField(default=False)
    priority = models.PositiveSmallIntegerField(choices=Priority.choices, default=Priority.MEDIUM)
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)   # set once on creation
    updated_at = models.DateTimeField(auto_now=True)       # refreshed on every save
    tags = models.ManyToManyField(Tag, related_name="todos", blank=True)



    class Meta:
        db_table = "todos"                
        ordering = ["-created_at"]         

    def __str__(self):
        return self.title

    @property
    def is_overdue(self):
        return (
            self.due_date is not None
            and not self.is_completed
            and self.due_date < timezone.localdate()
        )