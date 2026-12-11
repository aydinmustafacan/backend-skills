from __future__ import annotations

from dataclasses import replace
from typing import TypedDict, Unpack

from todo_app.domain.entity import utc_now
from todo_app.domain.errors import TodoListNotFoundError
from todo_app.domain.todo_list import TodoList
from todo_app.repositories.protocols import TodoListRepository


class TodoListChanges(TypedDict, total=False):
    name: str


class TodoListService:
    def __init__(self, lists: TodoListRepository) -> None:
        self._lists = lists

    def list_by_owner(self, owner_id: str, *, limit: int, offset: int) -> list[TodoList]:
        return self._lists.list_by_owner(owner_id, limit=limit, offset=offset)

    def create(self, owner_id: str, *, name: str) -> TodoList:
        todo_list = TodoList.create(owner_id=owner_id, name=name)
        return self._lists.save(todo_list)

    def get(self, owner_id: str, list_id: str) -> TodoList:
        """Another user's list is reported as missing, so its existence isn't revealed."""
        todo_list = self._lists.get_owned(list_id, owner_id)
        if todo_list is None:
            raise TodoListNotFoundError(list_id)
        return todo_list

    def update(self, owner_id: str, list_id: str, **changes: Unpack[TodoListChanges]) -> TodoList:
        todo_list = self.get(owner_id, list_id)
        if not changes:
            return todo_list
        updated = replace(todo_list, **changes, updated_at=utc_now())
        saved = self._lists.update(updated)
        if saved is None:
            raise TodoListNotFoundError(list_id)
        return saved

    def delete(self, owner_id: str, list_id: str) -> None:
        self.get(owner_id, list_id)
        if not self._lists.delete(list_id):
            raise TodoListNotFoundError(list_id)
