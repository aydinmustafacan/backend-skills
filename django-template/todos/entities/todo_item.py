"""Database model for to-do items."""

from django.db import models

from todos.domain import MAX_TITLE_LENGTH
from todos.entities.todo_list import TodoList


class TodoItem(models.Model):
    id = models.UUIDField(primary_key=True, editable=False)
    todo_list = models.ForeignKey(TodoList, on_delete=models.CASCADE, related_name="items")
    title = models.CharField(max_length=MAX_TITLE_LENGTH)
    completed = models.BooleanField(default=False)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        db_table = "todo_items"
