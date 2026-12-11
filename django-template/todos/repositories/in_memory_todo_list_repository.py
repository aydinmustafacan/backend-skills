"""In-memory to-do list repository."""

from uuid import UUID

from todos.domain import TodoList
from todos.repositories.in_memory_todo_store import InMemoryTodoStore
from todos.repositories.todo_list_repository import TodoListRepository


class InMemoryTodoListRepository(TodoListRepository):
    def __init__(self, store: InMemoryTodoStore) -> None:
        self._store = store

    def add(self, todo_list: TodoList) -> None:
        self._store.lists[todo_list.id] = todo_list

    def update(self, todo_list: TodoList) -> None:
        if todo_list.id in self._store.lists:
            self._store.lists[todo_list.id] = todo_list

    def delete(self, list_id: UUID) -> None:
        self._store.lists.pop(list_id, None)
        self._store.items = {
            item_id: item for item_id, item in self._store.items.items() if item.list_id != list_id
        }

    def find_by_id(self, list_id: UUID) -> TodoList | None:
        return self._store.lists.get(list_id)

    def list_by_owner(self, owner_id: UUID) -> list[TodoList]:
        owned = (t for t in self._store.lists.values() if t.owner_id == owner_id)
        return sorted(owned, key=lambda t: (t.created_at, t.id))


