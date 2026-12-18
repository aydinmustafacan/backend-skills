from abc import ABC, abstractmethod
from uuid import UUID

from app.todos.lists.model import TodoList


class TodoListRepository(ABC):
    @abstractmethod
    async def insert(self, todo_list: TodoList) -> TodoList:
        """Raises DuplicateError when the owner already has a list with that name."""

    @abstractmethod
    async def update(self, todo_list: TodoList) -> TodoList:
        """Raises DuplicateError when the owner already has another list with that name."""

    @abstractmethod
    async def find(self, list_id: UUID) -> TodoList | None: ...

    @abstractmethod
    async def find_by_owner(self, owner_id: str) -> list[TodoList]:
        """Ordered by name."""

    @abstractmethod
    async def find_or_insert_by_owner_and_name(self, todo_list: TodoList) -> TodoList:
        """The owner's list with that name, or ``todo_list`` inserted (an upsert in a database)."""
