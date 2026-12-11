"""SQL table and repository for users."""

from __future__ import annotations

from sqlalchemy import Column, Engine, String, Table, select
from sqlalchemy.exc import IntegrityError

from todo_app.domain.errors import EmailAlreadyRegisteredError
from todo_app.domain.user import User
from todo_app.repositories.sql.base import SqlRepository, UtcDateTime, metadata

users_table = Table(
    "users",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("email", String(254), nullable=False, unique=True),
    Column("password_hash", String(255), nullable=False),
    Column("created_at", UtcDateTime, nullable=False),
    Column("updated_at", UtcDateTime, nullable=False),
)


class SqlUserRepository(SqlRepository[User]):
    def __init__(self, engine: Engine) -> None:
        super().__init__(engine, users_table, User)

    def save(self, entity: User) -> User:
        try:
            return super().save(entity)
        except IntegrityError as error:
            raise EmailAlreadyRegisteredError(entity.email) from error

    def get_by_email(self, email: str) -> User | None:
        statement = select(self._table).where(self._table.c.email == email)
        with self._engine.connect() as connection:
            row = connection.execute(statement).first()
        return None if row is None else self._to_entity(row)
