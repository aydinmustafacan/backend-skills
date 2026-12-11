from uuid import UUID

from todos.domain import TodoItem, TodoItemNotFound
from todos.repositories.todo_item_repository import TodoItemRepository
from todos.services.todo_list_service import TodoListService


class TodoItemService:
    def __init__(
        self,
        todo_item_repository: TodoItemRepository,
        todo_list_service: TodoListService,
    ) -> None:
        self._items = todo_item_repository
        self._list_service = todo_list_service

    def get(self, owner_id: UUID, list_id: UUID, item_id: UUID) -> TodoItem:
        self._list_service.get_for_owner(owner_id, list_id)
        item = self._items.find_by_id(item_id)
        if item is None or item.list_id != list_id:
            raise TodoItemNotFound()
        return item

    def list_for_list(self, owner_id: UUID, list_id: UUID) -> list[TodoItem]:
        self._list_service.get_for_owner(owner_id, list_id)
        return self._items.list_by_list(list_id)

    def create(self, owner_id: UUID, list_id: UUID, title: str) -> TodoItem:
        self._list_service.get_for_owner(owner_id, list_id)
        item = TodoItem.create(list_id, title)
        self._items.add(item)
        return item

    def update(
        self,
        owner_id: UUID,
        list_id: UUID,
        item_id: UUID,
        title: str | None = None,
        completed: bool | None = None,
    ) -> TodoItem:
        updated = self.get(owner_id, list_id, item_id).changed(title, completed)
        self._items.update(updated)
        return updated

    def delete(self, owner_id: UUID, list_id: UUID, item_id: UUID) -> None:
        self.get(owner_id, list_id, item_id)
        self._items.delete(item_id)
