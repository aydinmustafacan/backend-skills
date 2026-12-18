"""The API tests drive the real app (every module, the real container) over HTTP. Only the clock is faked.

Each API test runs twice: on the in-memory repositories and on PostgreSQL. PostgreSQL runs in Docker through
Testcontainers: one container per session, migrated with Alembic, with every table emptied before each test.
Docker must be running. Without it the PostgreSQL tests fail rather than being skipped.
"""

import asyncio
from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool
from testcontainers.community.postgres import PostgresContainer

from app.core.clock import Clock
from app.core.database import Base
from app.core.di import Container
from app.core.module import Module
from app.main import MODULES, create_app

PASSWORD = "correct-horse-battery"
ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "admin-password-for-tests"
ENVIRONMENT = {
    "JWT_SECRET": "test-secret-" * 4,
    "ADMIN_EMAIL": ADMIN_EMAIL,
    "ADMIN_PASSWORD": ADMIN_PASSWORD,
}
NOW = datetime(2026, 1, 15, 9, 30, tzinfo=UTC)
ALEMBIC_INI = Path(__file__).parent.parent / "alembic.ini"
POSTGRES_IMAGE = "postgres:17"


def alembic_config(database_url: str) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = database_url
    config.attributes["configure_logging"] = False
    return config


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    """A migrated PostgreSQL database for the whole session."""
    with PostgresContainer(POSTGRES_IMAGE, driver="asyncpg") as postgres:
        url = postgres.get_connection_url()
        command.upgrade(alembic_config(url), "head")
        yield url


def empty_tables(database_url: str) -> None:
    async def truncate() -> None:
        engine = create_async_engine(database_url, poolclass=NullPool)
        async with engine.begin() as connection:
            await connection.execute(text(f"TRUNCATE {', '.join(Base.metadata.tables)} CASCADE"))
        await engine.dispose()

    asyncio.run(truncate())


@pytest.fixture(params=["memory", "postgres"])
def storage(request: pytest.FixtureRequest) -> dict[str, str]:
    """The settings that pick the storage: nothing for in-memory, DATABASE_URL for PostgreSQL."""
    if request.param == "memory":
        return {}
    url: str = request.getfixturevalue("postgres_url")
    empty_tables(url)
    return {"DATABASE_URL": url}


class FakeClock(Clock):
    def __init__(self) -> None:
        self.current = NOW

    def now(self) -> datetime:
        return self.current

    def advance(self, delta: timedelta) -> None:
        self.current += delta


Headers = dict[str, str]
AppFactory = Callable[..., TestClient]


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def make_client(clock: FakeClock, storage: dict[str, str]) -> Iterator[AppFactory]:
    """Builds a started app. Pass ``modules`` to run a subset, ``environment`` to change settings."""
    clients: list[TestClient] = []

    def make(*, modules: Sequence[Module] = MODULES, environment: dict[str, str] | None = None) -> TestClient:
        def use_fake_clock(container: Container) -> None:
            container.instance(Clock, clock)

        app = create_app(
            {**(ENVIRONMENT if environment is None else environment), **storage},
            modules=modules,
            overrides=use_fake_clock,
        )
        client = TestClient(app)
        client.__enter__()  # runs the lifespan: the admin account is created
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def client(make_client: AppFactory) -> TestClient:
    return make_client()


def unique_email() -> str:
    return f"{uuid4().hex}@example.com"


def login(client: TestClient, email: str, password: str) -> dict[str, Any]:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    tokens: dict[str, Any] = response.json()
    return tokens


def bearer(access_token: str) -> Headers:
    return {"Authorization": f"Bearer {access_token}"}


def sign_up(client: TestClient) -> Headers:
    """A new user, logged in: the headers to call the API as them."""
    email = unique_email()
    response = client.post("/api/auth/register", json={"email": email, "password": PASSWORD})
    assert response.status_code == 201, response.text
    return bearer(login(client, email, PASSWORD)["access_token"])


def admin(client: TestClient) -> Headers:
    return bearer(login(client, ADMIN_EMAIL, ADMIN_PASSWORD)["access_token"])
