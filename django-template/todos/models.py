"""Django discovers ORM entities through this module."""

from todos.entities.todo_item import TodoItem
from todos.entities.todo_list import TodoList

__all__ = ["TodoItem", "TodoList"]
