from abc import ABC, abstractmethod
from uuid import UUID

from app.todos.items.model import TodoItem


class TodoItemRepository(ABC):
    @abstractmethod
    async def insert(self, item: TodoItem) -> TodoItem: ...

    @abstractmethod
    async def update(self, item: TodoItem) -> TodoItem: ...

    @abstractmethod
    async def find(self, list_id: UUID, item_id: UUID) -> TodoItem | None: ...

    @abstractmethod
    async def find_by_list(self, list_id: UUID) -> list[TodoItem]: ...

    @abstractmethod
    async def delete(self, list_id: UUID, item_id: UUID) -> bool:
        """Whether the item existed."""
