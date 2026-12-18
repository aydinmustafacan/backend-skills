from copy import deepcopy
from uuid import UUID

from app.todos.items.model import TodoItem
from app.todos.items.repository import TodoItemRepository


class InMemoryTodoItemRepository(TodoItemRepository):
    def __init__(self) -> None:
        self._items: dict[UUID, TodoItem] = {}

    async def insert(self, item: TodoItem) -> TodoItem:
        self._items[item.id] = deepcopy(item)
        return deepcopy(item)

    async def update(self, item: TodoItem) -> TodoItem:
        return await self.insert(item)

    async def find(self, list_id: UUID, item_id: UUID) -> TodoItem | None:
        item = self._items.get(item_id)
        return deepcopy(item) if item is not None and item.list_id == list_id else None

    async def find_by_list(self, list_id: UUID) -> list[TodoItem]:
        return [deepcopy(item) for item in self._items.values() if item.list_id == list_id]

    async def delete(self, list_id: UUID, item_id: UUID) -> bool:
        if await self.find(list_id, item_id) is None:
            return False
        del self._items[item_id]
        return True
