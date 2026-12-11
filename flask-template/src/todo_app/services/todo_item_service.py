from __future__ import annotations

from dataclasses import replace
from typing import TypedDict, Unpack

from todo_app.domain.entity import utc_now
from todo_app.domain.errors import TodoItemNotFoundError, TodoListNotFoundError
from todo_app.domain.todo_item import TodoItem
from todo_app.repositories.protocols import TodoItemRepository, TodoListRepository


class TodoItemChanges(TypedDict, total=False):
    title: str
    description: str | None
    completed: bool


class TodoItemService:
    def __init__(self, items: TodoItemRepository, lists: TodoListRepository) -> None:
        self._items = items
        self._lists = lists

    def list_by_todo_list(
        self, owner_id: str, list_id: str, *, limit: int, offset: int
    ) -> list[TodoItem]:
        self._require_list(owner_id, list_id)
        return self._items.list_by_todo_list(list_id, limit=limit, offset=offset)

    def create(
        self, owner_id: str, list_id: str, *, title: str, description: str | None = None
    ) -> TodoItem:
        self._require_list(owner_id, list_id)
        item = TodoItem.create(list_id=list_id, title=title, description=description)
        return self._items.save(item)

    def get(self, owner_id: str, list_id: str, item_id: str) -> TodoItem:
        self._require_list(owner_id, list_id)
        item = self._items.get(item_id)
        if item is None or item.list_id != list_id:
            raise TodoItemNotFoundError(item_id)
        return item

    def update(
        self, owner_id: str, list_id: str, item_id: str, **changes: Unpack[TodoItemChanges]
    ) -> TodoItem:
        item = self.get(owner_id, list_id, item_id)
        if not changes:
            return item
        updated = replace(item, **changes, updated_at=utc_now())
        saved = self._items.update(updated)
        if saved is None:
            raise TodoItemNotFoundError(item_id)
        return saved

    def delete(self, owner_id: str, list_id: str, item_id: str) -> None:
        self.get(owner_id, list_id, item_id)
        if not self._items.delete(item_id):
            raise TodoItemNotFoundError(item_id)

    def _require_list(self, owner_id: str, list_id: str) -> None:
        if self._lists.get_owned(list_id, owner_id) is None:
            raise TodoListNotFoundError(list_id)
