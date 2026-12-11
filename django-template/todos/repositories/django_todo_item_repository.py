"""To-do item repository on the Django ORM."""

from uuid import UUID

from todos import models as orm
from todos.domain import TodoItem
from todos.repositories.todo_item_repository import TodoItemRepository

_OLDEST_FIRST = ("created_at", "id")


def _to_item(row: orm.TodoItem) -> TodoItem:
    return TodoItem(
        id=row.id,
        list_id=row.todo_list_id,
        title=row.title,
        completed=row.completed,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class DjangoTodoItemRepository(TodoItemRepository):
    def add(self, item: TodoItem) -> None:
        orm.TodoItem.objects.create(
            id=item.id,
            todo_list_id=item.list_id,
            title=item.title,
            completed=item.completed,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    def update(self, item: TodoItem) -> None:
        orm.TodoItem.objects.filter(pk=item.id).update(
            title=item.title,
            completed=item.completed,
            updated_at=item.updated_at,
        )

    def delete(self, item_id: UUID) -> None:
        orm.TodoItem.objects.filter(pk=item_id).delete()

    def find_by_id(self, item_id: UUID) -> TodoItem | None:
        row = orm.TodoItem.objects.filter(pk=item_id).first()
        return _to_item(row) if row else None

    def list_by_list(self, list_id: UUID) -> list[TodoItem]:
        rows = orm.TodoItem.objects.filter(todo_list_id=list_id).order_by(*_OLDEST_FIRST)
        return [_to_item(row) for row in rows]
