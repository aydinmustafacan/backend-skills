from copy import deepcopy
from uuid import UUID

from app.core.errors import DuplicateError
from app.todos.lists.model import TodoList
from app.todos.lists.repository import TodoListRepository


class InMemoryTodoListRepository(TodoListRepository):
    def __init__(self) -> None:
        self._lists: dict[UUID, TodoList] = {}

    async def insert(self, todo_list: TodoList) -> TodoList:
        return self._save(todo_list)

    async def update(self, todo_list: TodoList) -> TodoList:
        return self._save(todo_list)

    async def find(self, list_id: UUID) -> TodoList | None:
        return deepcopy(self._lists.get(list_id))

    async def find_by_owner(self, owner_id: str) -> list[TodoList]:
        lists = [deepcopy(t) for t in self._lists.values() if t.owner_id == owner_id]
        return sorted(lists, key=lambda t: t.name)

    async def find_or_insert_by_owner_and_name(self, todo_list: TodoList) -> TodoList:
        for existing in self._lists.values():
            if existing.owner_id == todo_list.owner_id and existing.name == todo_list.name:
                return deepcopy(existing)
        return await self.insert(todo_list)

    def _save(self, todo_list: TodoList) -> TodoList:
        """Names are unique per owner (a unique constraint in the database)."""
        for existing in self._lists.values():
            if (
                existing.id != todo_list.id
                and existing.owner_id == todo_list.owner_id
                and existing.name == todo_list.name
            ):
                raise DuplicateError()
        self._lists[todo_list.id] = deepcopy(todo_list)
        return deepcopy(todo_list)
