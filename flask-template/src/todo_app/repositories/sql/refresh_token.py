"""SQL table and repository for refresh tokens."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Column, Engine, ForeignKey, Index, String, Table, delete, select, update

from todo_app.domain.refresh_token import RefreshToken
from todo_app.repositories.sql.base import SqlRepository, UtcDateTime, metadata

refresh_tokens_table = Table(
    "refresh_tokens",
    metadata,
    Column("id", String(36), primary_key=True),
    Column(
        "user_id",
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("family_id", String(36), nullable=False),
    Column("token_hash", String(64), nullable=False, unique=True),
    Column("expires_at", UtcDateTime, nullable=False),
    Column("revoked_at", UtcDateTime),
    Column("created_at", UtcDateTime, nullable=False),
    Column("updated_at", UtcDateTime, nullable=False),
    Index("ix_refresh_tokens_family_id", "family_id"),
    Index("ix_refresh_tokens_expires_at", "expires_at"),
)


class SqlRefreshTokenRepository(SqlRepository[RefreshToken]):
    def __init__(self, engine: Engine) -> None:
        super().__init__(engine, refresh_tokens_table, RefreshToken)

    def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        statement = select(self._table).where(self._table.c.token_hash == token_hash)
        with self._engine.connect() as connection:
            row = connection.execute(statement).first()
        return None if row is None else self._to_entity(row)

    def revoke(self, token_id: str, *, revoked_at: datetime) -> bool:
        statement = (
            update(self._table)
            .where(self._table.c.id == token_id, self._table.c.revoked_at.is_(None))
            .values(revoked_at=revoked_at, updated_at=revoked_at)
        )
        with self._engine.begin() as connection:
            return connection.execute(statement).rowcount == 1

    def revoke_family(self, family_id: str, *, revoked_at: datetime) -> None:
        statement = (
            update(self._table)
            .where(self._table.c.family_id == family_id, self._table.c.revoked_at.is_(None))
            .values(revoked_at=revoked_at, updated_at=revoked_at)
        )
        with self._engine.begin() as connection:
            connection.execute(statement)

    def delete_expired(self, *, before: datetime) -> int:
        statement = delete(self._table).where(self._table.c.expires_at < before)
        with self._engine.begin() as connection:
            return connection.execute(statement).rowcount
