"""Persistence contract for to-do items."""

from abc import ABC, abstractmethod
from uuid import UUID

from todos.domain import TodoItem


class TodoItemRepository(ABC):
    @abstractmethod
    def add(self, item: TodoItem) -> None: ...

    @abstractmethod
    def update(self, item: TodoItem) -> None: ...

    @abstractmethod
    def delete(self, item_id: UUID) -> None: ...

    @abstractmethod
    def find_by_id(self, item_id: UUID) -> TodoItem | None: ...

    @abstractmethod
    def list_by_list(self, list_id: UUID) -> list[TodoItem]:
        """Return the list's items, oldest first."""
