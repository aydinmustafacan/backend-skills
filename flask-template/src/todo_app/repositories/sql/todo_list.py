"""SQL table and repository for to-do lists."""

from __future__ import annotations

from sqlalchemy import Column, Engine, ForeignKey, Index, String, Table, select

from todo_app.domain.todo_list import TodoList
from todo_app.repositories.sql.base import SqlRepository, UtcDateTime, metadata

todo_lists_table = Table(
    "todo_lists",
    metadata,
    Column("id", String(36), primary_key=True),
    Column(
        "owner_id",
        String(36),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_todo_lists_owner_id_users"),
        nullable=False,
    ),
    Column("name", String(255), nullable=False),
    Column("created_at", UtcDateTime, nullable=False),
    Column("updated_at", UtcDateTime, nullable=False),
    Index("ix_todo_lists_owner_id_created_at_id", "owner_id", "created_at", "id"),
)


class SqlTodoListRepository(SqlRepository[TodoList]):
    def __init__(self, engine: Engine) -> None:
        super().__init__(engine, todo_lists_table, TodoList)

    def get_owned(self, list_id: str, owner_id: str) -> TodoList | None:
        statement = select(self._table).where(
            self._table.c.id == list_id, self._table.c.owner_id == owner_id
        )
        with self._engine.connect() as connection:
            row = connection.execute(statement).first()
        return None if row is None else self._to_entity(row)

    def list_by_owner(self, owner_id: str, *, limit: int, offset: int) -> list[TodoList]:
        statement = select(self._table).where(self._table.c.owner_id == owner_id)
        return self._fetch_page(statement, limit=limit, offset=offset)
