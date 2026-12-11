"""Shared in-memory state for to-do repositories."""

from uuid import UUID

from todos.domain import TodoItem, TodoList


class InMemoryTodoStore:
    """Shared by both repositories, so deleting a list can also remove its items."""

    def __init__(self) -> None:
        self.lists: dict[UUID, TodoList] = {}
        self.items: dict[UUID, TodoItem] = {}


