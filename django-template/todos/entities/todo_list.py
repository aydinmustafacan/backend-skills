"""Database model for to-do lists."""

from django.conf import settings
from django.db import models

from todos.domain import MAX_TITLE_LENGTH


class TodoList(models.Model):
    id = models.UUIDField(primary_key=True, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="todo_lists"
    )
    title = models.CharField(max_length=MAX_TITLE_LENGTH)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        db_table = "todo_lists"
