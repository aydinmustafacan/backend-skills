"""PostgreSQL through SQLAlchemy async (asyncpg).

``DATABASE_URL`` turns it on. Without it the app keeps the in-memory repositories and logs a warning. A URL
that is set but unusable stops the boot. Each repository call runs in its own transaction, so every call
is atomic on its own, as the in-memory repositories are. Writes that span calls are not one transaction.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, MetaData, TypeDecorator
from sqlalchemy.engine import Dialect, make_url
from sqlalchemy.exc import ArgumentError, IntegrityError, InvalidRequestError, NoSuchModuleError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.di import Container
from app.core.settings import Environment

log = logging.getLogger(__name__)

UNIQUE_VIOLATION = "23505"


class Base(DeclarativeBase):
    """Every table's base. Alembic compares the migrations against ``Base.metadata``."""

    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class UtcDateTime(TypeDecorator[datetime]):
    """``timestamptz`` that only accepts timezone-aware values, so a naive datetime cannot be stored."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("naive datetime: use a timezone-aware UTC datetime")
        return value

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return value.astimezone(UTC) if value is not None else None


class Database:
    def __init__(self, url: str, *, pool_size: int = 5) -> None:
        self.engine = create_async_engine(url, pool_size=pool_size, pool_pre_ping=True)
        self._sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    @classmethod
    def from_environment(cls, environment: Environment) -> "Database | None":
        url = environment.get("DATABASE_URL")
        if url is None:
            log.warning("DATABASE_URL is not set: data is kept in memory and lost on restart")
            return None
        pool_size = environment.get_int("DATABASE_POOL_SIZE", 5)
        # The messages never include the URL: it may contain a password.
        try:
            if make_url(url).get_backend_name() != "postgresql":
                raise ValueError("DATABASE_URL must be a PostgreSQL URL (postgresql+asyncpg://...)")
            return cls(url, pool_size=pool_size)
        except (ArgumentError, NoSuchModuleError, InvalidRequestError, ImportError):
            raise ValueError(
                "DATABASE_URL is not a usable async database URL (expected postgresql+asyncpg://...)"
            ) from None

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        """A session in a transaction: committed when the block ends, rolled back if it raises."""
        async with self._sessions() as session, session.begin():
            yield session

    async def dispose(self) -> None:
        await self.engine.dispose()


def is_unique_violation(error: IntegrityError) -> bool:
    cause: Any = error.orig.__cause__ if error.orig is not None else None
    return getattr(error.orig, "sqlstate", None) == UNIQUE_VIOLATION or (
        getattr(cause, "sqlstate", None) == UNIQUE_VIOLATION
    )


def bind_repository[T](
    container: Container, abstraction: type[T], *, sql: type[T], in_memory: type[T]
) -> None:
    """Bind the SQL implementation when a database is configured, else the in-memory one."""
    container.bind(abstraction, sql if container.is_bound(Database) else in_memory)
