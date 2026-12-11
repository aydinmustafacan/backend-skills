"""In-memory to-do item repository."""

from uuid import UUID

from todos.domain import TodoItem
from todos.repositories.in_memory_todo_store import InMemoryTodoStore
from todos.repositories.todo_item_repository import TodoItemRepository


class InMemoryTodoItemRepository(TodoItemRepository):
    def __init__(self, store: InMemoryTodoStore) -> None:
        self._store = store

    def add(self, item: TodoItem) -> None:
        self._store.items[item.id] = item

    def update(self, item: TodoItem) -> None:
        if item.id in self._store.items:
            self._store.items[item.id] = item

    def delete(self, item_id: UUID) -> None:
        self._store.items.pop(item_id, None)

    def find_by_id(self, item_id: UUID) -> TodoItem | None:
        return self._store.items.get(item_id)

    def list_by_list(self, list_id: UUID) -> list[TodoItem]:
        items = (i for i in self._store.items.values() if i.list_id == list_id)
        return sorted(items, key=lambda i: (i.created_at, i.id))
