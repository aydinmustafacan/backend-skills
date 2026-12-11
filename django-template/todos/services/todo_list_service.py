from uuid import UUID

from todos.domain import TodoList, TodoListNotFound
from todos.repositories.todo_list_repository import TodoListRepository


class TodoListService:
    def __init__(self, todo_list_repository: TodoListRepository) -> None:
        self._lists = todo_list_repository

    def get_for_owner(self, owner_id: UUID, list_id: UUID) -> TodoList:
        """The single ownership gate for lists and, through TodoItemService, items.

        Someone else's list raises the same error as a missing one, so ids can't be
        probed to learn what exists.
        """
        todo_list = self._lists.find_by_id(list_id)
        if todo_list is None or todo_list.owner_id != owner_id:
            raise TodoListNotFound()
        return todo_list

    def list_for_owner(self, owner_id: UUID) -> list[TodoList]:
        return self._lists.list_by_owner(owner_id)

    def create(self, owner_id: UUID, title: str) -> TodoList:
        todo_list = TodoList.create(owner_id, title)
        self._lists.add(todo_list)
        return todo_list

    def rename(self, owner_id: UUID, list_id: UUID, title: str) -> TodoList:
        renamed = self.get_for_owner(owner_id, list_id).renamed(title)
        self._lists.update(renamed)
        return renamed

    def delete(self, owner_id: UUID, list_id: UUID) -> None:
        self.get_for_owner(owner_id, list_id)
        self._lists.delete(list_id)
