"""Choose a backend from the connection URL.

Backend modules are imported on demand so a deployment only installs its own driver.
"""

from __future__ import annotations

from todo_app.repositories.protocols import Database


def create_database(url: str) -> Database:
    scheme = url.partition(":")[0].partition("+")[0]
    if scheme == "mongodb":
        return _create_mongo_database(url)
    return _create_sql_database(url)


def _create_sql_database(url: str) -> Database:
    from sqlalchemy import create_engine

    from todo_app.repositories.sql import SqlDatabase

    return SqlDatabase(create_engine(url, pool_pre_ping=True))


def _create_mongo_database(url: str) -> Database:
    from pymongo import MongoClient

    from todo_app.repositories.mongo import MongoDatabase

    client: MongoClient[dict[str, object]] = MongoClient(url, tz_aware=True)
    return MongoDatabase(client, client.get_default_database())
