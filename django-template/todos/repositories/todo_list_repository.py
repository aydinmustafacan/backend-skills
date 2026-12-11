"""Persistence contract for to-do lists."""

from abc import ABC, abstractmethod
from uuid import UUID

from todos.domain import TodoList


class TodoListRepository(ABC):
    @abstractmethod
    def add(self, todo_list: TodoList) -> None: ...

    @abstractmethod
    def update(self, todo_list: TodoList) -> None: ...

    @abstractmethod
    def delete(self, list_id: UUID) -> None:
        """Delete the list AND all of its items, atomically."""

    @abstractmethod
    def find_by_id(self, list_id: UUID) -> TodoList | None: ...

    @abstractmethod
    def list_by_owner(self, owner_id: UUID) -> list[TodoList]:
        """Return the owner's lists, oldest first."""


