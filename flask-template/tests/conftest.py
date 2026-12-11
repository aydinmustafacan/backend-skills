"""Shared fixtures. Every test using `database` runs once per backend.

SQLite and an in-memory Mongo always run. To include real servers, list their URLs:

    TEST_DATABASE_URLS="postgresql+psycopg://...,mysql+pymysql://...,mongodb://.../todo_test"

Tests leave their rows behind and rely on unique emails to stay independent, so use
disposable test databases.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import mongomock
import pytest
from flask import Flask
from flask.testing import FlaskClient

from todo_app.config import Settings
from todo_app.domain.user import User
from todo_app.main import build_app
from todo_app.repositories.factory import create_database
from todo_app.repositories.mongo import MongoDatabase
from todo_app.repositories.protocols import Database

EXTERNAL_URLS = [url for url in os.environ.get("TEST_DATABASE_URLS", "").split(",") if url]

PASSWORD = "correct-horse-battery"
TEST_SETTINGS = Settings(
    database_url="unused",
    jwt_secret="test-secret-" * 6,
    auth_rate_limit="10000 per minute",
)


def unique_email() -> str:
    return f"{uuid4().hex}@example.com"


def _create_test_database(backend: str, tmp_path: Path) -> Database:
    if backend == "sqlite":
        return create_database(f"sqlite:///{tmp_path / 'test.db'}")
    if backend == "mongomock":
        client: Any = mongomock.MongoClient(tz_aware=True)
        return MongoDatabase(client, client["todo_test"])
    return create_database(backend)


def _backend_id(backend: str) -> str:
    return backend.partition(":")[0]


@pytest.fixture(params=["sqlite", "mongomock", *EXTERNAL_URLS], ids=_backend_id)
def database(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[Database]:
    db = _create_test_database(request.param, tmp_path)
    db.initialize()
    yield db
    db.close()


@pytest.fixture
def owner(database: Database) -> User:
    return database.users.save(User.create(email=unique_email(), password_hash="unused"))


@pytest.fixture
def app(database: Database) -> Flask:
    return build_app(database, TEST_SETTINGS)


@pytest.fixture
def anonymous_client(app: Flask) -> FlaskClient:
    return app.test_client()


@pytest.fixture
def make_client(app: Flask) -> Callable[[], FlaskClient]:
    """Build clients that are each logged in as a new user."""

    def _make_client() -> FlaskClient:
        client = app.test_client()
        credentials = {"email": unique_email(), "password": PASSWORD}
        assert client.post("/api/v1/auth/register", json=credentials).status_code == 201
        token = client.post("/api/v1/auth/login", json=credentials).get_json()["access_token"]
        client.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {token}"
        return client

    return _make_client


@pytest.fixture
def client(make_client: Callable[[], FlaskClient]) -> FlaskClient:
    return make_client()
