"""SQL table and repository for to-do items."""

from __future__ import annotations

from sqlalchemy import Boolean, Column, Engine, ForeignKey, Index, String, Table, Text, select
from sqlalchemy.exc import IntegrityError

from todo_app.domain.errors import TodoListNotFoundError
from todo_app.domain.todo_item import TodoItem
from todo_app.repositories.sql.base import SqlRepository, UtcDateTime, metadata

todo_items_table = Table(
    "todo_items",
    metadata,
    Column("id", String(36), primary_key=True),
    Column(
        "list_id",
        String(36),
        ForeignKey("todo_lists.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("title", String(255), nullable=False),
    Column("description", Text),
    Column("completed", Boolean, nullable=False),
    Column("created_at", UtcDateTime, nullable=False),
    Column("updated_at", UtcDateTime, nullable=False),
    Index("ix_todo_items_list_id_created_at_id", "list_id", "created_at", "id"),
)


class SqlTodoItemRepository(SqlRepository[TodoItem]):
    def __init__(self, engine: Engine) -> None:
        super().__init__(engine, todo_items_table, TodoItem)

    def save(self, entity: TodoItem) -> TodoItem:
        try:
            return super().save(entity)
        except IntegrityError as error:
            # The parent list was deleted after the service checked that it exists.
            raise TodoListNotFoundError(entity.list_id) from error

    def list_by_todo_list(self, list_id: str, *, limit: int, offset: int) -> list[TodoItem]:
        statement = select(self._table).where(self._table.c.list_id == list_id)
        return self._fetch_page(statement, limit=limit, offset=offset)
