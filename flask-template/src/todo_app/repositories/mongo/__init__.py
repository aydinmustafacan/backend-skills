"""MongoDB backend."""

from __future__ import annotations

from pymongo import ASCENDING, MongoClient
from pymongo.database import Database as PyMongoDatabase

from todo_app.repositories.mongo.base import PAGE_ORDER, Document
from todo_app.repositories.mongo.refresh_token import MongoRefreshTokenRepository
from todo_app.repositories.mongo.todo_item import MongoTodoItemRepository
from todo_app.repositories.mongo.todo_list import MongoTodoListRepository
from todo_app.repositories.mongo.user import MongoUserRepository
from todo_app.repositories.protocols import (
    RefreshTokenRepository,
    TodoItemRepository,
    TodoListRepository,
    UserRepository,
)


class MongoDatabase:
    def __init__(self, client: MongoClient[Document], database: PyMongoDatabase[Document]) -> None:
        """Takes a client created with `tz_aware=True`, so datetimes come back in UTC."""
        self._client = client
        self._users = database["users"]
        self._refresh_tokens = database["refresh_tokens"]
        self._lists = database["todo_lists"]
        self._items = database["todo_items"]
        self.users: UserRepository = MongoUserRepository(self._users)
        self.refresh_tokens: RefreshTokenRepository = MongoRefreshTokenRepository(
            self._refresh_tokens
        )
        self.todo_lists: TodoListRepository = MongoTodoListRepository(self._lists, self._items)
        self.todo_items: TodoItemRepository = MongoTodoItemRepository(self._items)

    def initialize(self) -> None:
        self._users.create_index("email", unique=True)
        self._refresh_tokens.create_index("token_hash", unique=True)
        self._refresh_tokens.create_index("family_id")
        self._refresh_tokens.create_index("expires_at")
        self._lists.create_index([("owner_id", ASCENDING), *PAGE_ORDER])
        self._items.create_index([("list_id", ASCENDING), *PAGE_ORDER])

    def close(self) -> None:
        self._client.close()
