"""To-do list repository on the Django ORM."""

from uuid import UUID

from todos import models as orm
from todos.domain import TodoList
from todos.repositories.todo_list_repository import TodoListRepository

_OLDEST_FIRST = ("created_at", "id")


def _to_list(row: orm.TodoList) -> TodoList:
    return TodoList(
        id=row.id,
        owner_id=row.owner_id,
        title=row.title,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class DjangoTodoListRepository(TodoListRepository):
    def add(self, todo_list: TodoList) -> None:
        orm.TodoList.objects.create(
            id=todo_list.id,
            owner_id=todo_list.owner_id,
            title=todo_list.title,
            created_at=todo_list.created_at,
            updated_at=todo_list.updated_at,
        )

    def update(self, todo_list: TodoList) -> None:
        orm.TodoList.objects.filter(pk=todo_list.id).update(
            title=todo_list.title,
            updated_at=todo_list.updated_at,
        )

    def delete(self, list_id: UUID) -> None:
        orm.TodoList.objects.filter(pk=list_id).delete()  # Items go via on_delete=CASCADE.

    def find_by_id(self, list_id: UUID) -> TodoList | None:
        row = orm.TodoList.objects.filter(pk=list_id).first()
        return _to_list(row) if row else None

    def list_by_owner(self, owner_id: UUID) -> list[TodoList]:
        rows = orm.TodoList.objects.filter(owner_id=owner_id).order_by(*_OLDEST_FIRST)
        return [_to_list(row) for row in rows]


