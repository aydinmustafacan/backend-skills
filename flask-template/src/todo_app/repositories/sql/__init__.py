"""SQLAlchemy Core backend for SQLite, MySQL and PostgreSQL."""

from __future__ import annotations

from pathlib import Path
from sqlite3 import Connection as SqliteConnection

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, event

from todo_app.repositories.protocols import (
    RefreshTokenRepository,
    TodoItemRepository,
    TodoListRepository,
    UserRepository,
)
from todo_app.repositories.sql.base import UtcDateTime as UtcDateTime
from todo_app.repositories.sql.base import metadata as metadata
from todo_app.repositories.sql.refresh_token import SqlRefreshTokenRepository
from todo_app.repositories.sql.todo_item import SqlTodoItemRepository
from todo_app.repositories.sql.todo_list import SqlTodoListRepository
from todo_app.repositories.sql.user import SqlUserRepository


class SqlDatabase:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self.users: UserRepository = SqlUserRepository(engine)
        self.refresh_tokens: RefreshTokenRepository = SqlRefreshTokenRepository(engine)
        self.todo_lists: TodoListRepository = SqlTodoListRepository(engine)
        self.todo_items: TodoItemRepository = SqlTodoItemRepository(engine)
        if engine.dialect.name == "sqlite":
            event.listen(engine, "connect", _enable_sqlite_foreign_keys)

    def initialize(self) -> None:
        config = Config()
        config.set_main_option(
            "script_location", str(Path(__file__).resolve().parents[2] / "migrations")
        )
        is_sqlite = self._engine.dialect.name == "sqlite"
        with self._engine.connect() as connection:
            if is_sqlite:
                # Alembic alters SQLite tables by copying and dropping them. With foreign
                # keys on, that DROP fires ON DELETE CASCADE and wipes the child rows.
                _set_sqlite_foreign_keys(connection, "OFF")
            try:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
                connection.commit()
            finally:
                connection.rollback()
                if is_sqlite:
                    _set_sqlite_foreign_keys(connection, "ON")

    def close(self) -> None:
        self._engine.dispose()


def _set_sqlite_foreign_keys(connection: Connection, state: str) -> None:
    connection.exec_driver_sql(f"PRAGMA foreign_keys={state}")
    connection.commit()


def _enable_sqlite_foreign_keys(connection: SqliteConnection, _record: object) -> None:
    # SQLite ignores foreign keys, including ON DELETE CASCADE, unless each connection opts in.
    connection.execute("PRAGMA foreign_keys=ON").close()
