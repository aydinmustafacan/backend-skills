"""Tests for what the per-backend suites can't reach: wiring and SQL-only failure paths."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from flask.testing import FlaskClient
from sqlalchemy import create_engine, inspect, text

from tests.conftest import PASSWORD, TEST_SETTINGS
from todo_app.config import Settings
from todo_app.domain.errors import TodoListNotFoundError
from todo_app.domain.todo_item import TodoItem
from todo_app.main import build_app, create_app
from todo_app.repositories.factory import create_database
from todo_app.repositories.mongo import MongoDatabase
from todo_app.repositories.protocols import Database
from todo_app.repositories.sql import SqlDatabase, metadata


@pytest.fixture
def sqlite_database(tmp_path: Path) -> Iterator[Database]:
    database = create_database(f"sqlite:///{tmp_path / 'test.db'}")
    database.initialize()
    yield database
    database.close()


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("sqlite:///todo.db", SqlDatabase),
        ("mongodb://localhost:27017/todo", MongoDatabase),
        ("mongodb+srv://example.com/todo", MongoDatabase),
    ],
)
def test_factory_selects_backend_from_url(
    url: str, expected: type, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Stops mongodb+srv from doing a real DNS lookup when the client is created.
    monkeypatch.setattr("pymongo.MongoClient", lambda *_args, **_kwargs: _FakeMongoClient())

    assert isinstance(create_database(url), expected)


class _FakeMongoClient:
    def get_default_database(self) -> dict[str, None]:
        return {"users": None, "refresh_tokens": None, "todo_lists": None, "todo_items": None}


def test_adding_item_to_a_deleted_list_is_reported_as_not_found(
    sqlite_database: Database,
) -> None:
    """Covers a list being deleted between the service's check and the insert."""
    orphan = TodoItem.create(list_id="deleted", title="Milk")

    with pytest.raises(TodoListNotFoundError):
        sqlite_database.todo_items.save(orphan)


def test_sql_initialize_applies_all_migrations(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    database = create_database(url)
    assert isinstance(database, SqlDatabase)
    try:
        database.initialize()
        engine = create_engine(url)
        try:
            with engine.connect() as connection:
                assert connection.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one() == ("0002_users_and_auth")
                assert {"users", "refresh_tokens", "todo_lists", "todo_items"} <= set(
                    inspect(connection).get_table_names()
                )
        finally:
            engine.dispose()
        database.initialize()
    finally:
        database.close()


def test_migrations_match_the_table_definitions(sqlite_database: Database) -> None:
    assert isinstance(sqlite_database, SqlDatabase)

    with sqlite_database._engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), metadata)

    assert differences == []


def _alembic_config() -> Config:
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).parents[1] / "src/todo_app/migrations")
    )
    return config


def test_upgrading_a_populated_database_keeps_lists_and_items(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = f"sqlite:///{tmp_path / 'existing.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    command.upgrade(_alembic_config(), "0001_initial")
    now = "2026-01-01 00:00:00.000000"
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO todo_lists (id, name, created_at, updated_at) "
                "VALUES ('list-1', 'Old list', :now, :now)"
            ),
            {"now": now},
        )
        connection.execute(
            text(
                "INSERT INTO todo_items "
                "(id, list_id, title, completed, created_at, updated_at) "
                "VALUES ('item-1', 'list-1', 'Old item', 0, :now, :now)"
            ),
            {"now": now},
        )
    engine.dispose()

    database = create_database(url)
    try:
        # The real startup path, which runs with SQLite foreign keys enabled.
        database.initialize()

        todo_list = database.todo_lists.get("list-1")
        assert todo_list is not None
        assert database.todo_items.get("item-1") is not None
        legacy_owner = database.users.get(todo_list.owner_id)
        assert legacy_owner is not None

        client = build_app(database, TEST_SETTINGS).test_client()
        response = client.post(
            "/api/v1/auth/login", json={"email": legacy_owner.email, "password": PASSWORD}
        )
        assert response.status_code == 401

        # Foreign keys must be back on once migrations finish.
        with pytest.raises(TodoListNotFoundError):
            database.todo_items.save(TodoItem.create(list_id="missing", title="Orphan"))
    finally:
        database.close()


def test_migrations_can_be_downgraded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    url = f"sqlite:///{tmp_path / 'downgrade.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = _alembic_config()
    command.upgrade(config, "head")

    command.downgrade(config, "0001_initial")

    engine = create_engine(url)
    try:
        inspector = inspect(engine)
        assert "users" not in inspector.get_table_names()
        assert "owner_id" not in {column["name"] for column in inspector.get_columns("todo_lists")}
    finally:
        engine.dispose()


def test_migrations_do_not_need_the_jwt_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'migrate.db'}")

    command.upgrade(_alembic_config(), "head")


def test_auto_migrate_off_leaves_the_schema_to_the_release_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = f"sqlite:///{tmp_path / 'release.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("JWT_SECRET", TEST_SETTINGS.jwt_secret)
    monkeypatch.setenv("AUTO_MIGRATE", "false")
    engine = create_engine(url)

    app = create_app()
    assert inspect(engine).get_table_names() == []

    result = app.test_cli_runner().invoke(args=["initialize-database"])

    assert result.exit_code == 0
    assert "users" in inspect(engine).get_table_names()
    engine.dispose()


@pytest.mark.parametrize("secret", [None, "", "too-short"])
def test_startup_refuses_a_missing_or_weak_jwt_secret(
    secret: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)
    if secret is not None:
        monkeypatch.setenv("JWT_SECRET", secret)

    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings.from_env()


def test_settings_repr_hides_the_jwt_secret() -> None:
    assert TEST_SETTINGS.jwt_secret not in repr(TEST_SETTINGS)


def test_unhandled_error_returns_generic_json_500(
    sqlite_database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    def explode(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("secret connection string")

    monkeypatch.setattr(sqlite_database.users, "get_by_email", explode)
    client: FlaskClient = build_app(sqlite_database, TEST_SETTINGS).test_client()

    response = client.post("/api/v1/auth/login", json={"email": "a@b.co", "password": "x"})

    assert response.status_code == 500
    assert "secret" not in response.get_data(as_text=True)
    assert response.get_json()["error"]["code"] == "internal_server_error"


def test_create_app_reads_database_url_from_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "from_env.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("JWT_SECRET", TEST_SETTINGS.jwt_secret)

    response = (
        create_app()
        .test_client()
        .post("/api/v1/auth/register", json={"email": "a@example.com", "password": PASSWORD})
    )

    assert response.status_code == 201
    assert db_file.exists()
