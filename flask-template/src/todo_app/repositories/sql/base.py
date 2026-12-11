"""Shared SQLAlchemy Core repository behavior and column types."""

from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    Dialect,
    Engine,
    MetaData,
    Row,
    Select,
    Table,
    TypeDecorator,
    delete,
    insert,
    select,
    update,
)
from sqlalchemy.dialects import mysql
from sqlalchemy.types import TypeEngine

from todo_app.domain.entity import Entity


class UtcDateTime(TypeDecorator[datetime]):
    """Store aware datetimes as naive UTC and restore them as aware.

    SQLite and MySQL cannot keep a timezone, so doing this on every dialect gives
    identical values whichever backend is configured.
    """

    impl = DateTime
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == "mysql":
            # MySQL's DATETIME drops fractional seconds unless told otherwise.
            return dialect.type_descriptor(mysql.DATETIME(fsp=3))
        return dialect.type_descriptor(DateTime())

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return None if value is None else value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return None if value is None else value.replace(tzinfo=UTC)


metadata = MetaData()


class SqlRepository[T: Entity]:
    """CRUD for an entity whose dataclass fields match its table's columns.

    Each call runs in its own transaction, so one instance is safe to share across threads.
    """

    def __init__(self, engine: Engine, table: Table, entity_type: type[T]) -> None:
        self._engine = engine
        self._table = table
        self._entity_type = entity_type

    def save(self, entity: T) -> T:
        with self._engine.begin() as connection:
            connection.execute(insert(self._table).values(**asdict(entity)))
        return entity

    def get(self, entity_id: str) -> T | None:
        statement = select(self._table).where(self._table.c.id == entity_id)
        with self._engine.connect() as connection:
            row = connection.execute(statement).first()
        return None if row is None else self._to_entity(row)

    def update(self, entity: T) -> T | None:
        statement = (
            update(self._table).where(self._table.c.id == entity.id).values(**asdict(entity))
        )
        with self._engine.begin() as connection:
            updated = connection.execute(statement).rowcount == 1
        return entity if updated else None

    def delete(self, entity_id: str) -> bool:
        statement = delete(self._table).where(self._table.c.id == entity_id)
        with self._engine.begin() as connection:
            return connection.execute(statement).rowcount == 1

    def _fetch_page(self, statement: Select[Any], *, limit: int, offset: int) -> list[T]:
        page = statement.order_by(self._table.c.created_at, self._table.c.id)
        with self._engine.connect() as connection:
            rows = connection.execute(page.limit(limit).offset(offset)).all()
        return [self._to_entity(row) for row in rows]

    def _to_entity(self, row: Row[Any]) -> T:
        return self._entity_type(**row._mapping)
