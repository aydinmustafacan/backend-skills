"""Persistence contracts.

Services depend only on these protocols. A new backend needs no changes above this
layer: it implements `Database`, passes `tests/test_repository_contract.py`, and gets a
branch in `factory.create_database`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from todo_app.domain.refresh_token import RefreshToken
from todo_app.domain.todo_item import TodoItem
from todo_app.domain.todo_list import TodoList
from todo_app.domain.user import User


class Repository[T](Protocol):
    def save(self, entity: T) -> T:
        """Persist and return a new entity."""
        ...

    def get(self, entity_id: str) -> T | None:
        """Return the entity, or None if it does not exist."""
        ...

    def update(self, entity: T) -> T | None:
        """Overwrite and return the entity, or None if it does not exist."""
        ...

    def delete(self, entity_id: str) -> bool:
        """Remove the entity. Return False if it does not exist."""
        ...


class TodoListRepository(Repository[TodoList], Protocol):
    def get_owned(self, list_id: str, owner_id: str) -> TodoList | None:
        """Return the list only if it belongs to this owner."""
        ...

    def list_by_owner(self, owner_id: str, *, limit: int, offset: int) -> list[TodoList]:
        """Return a page of one owner's lists, oldest first."""
        ...

    def delete(self, entity_id: str) -> bool:
        """Remove the list and every item in it."""
        ...


class TodoItemRepository(Repository[TodoItem], Protocol):
    def list_by_todo_list(self, list_id: str, *, limit: int, offset: int) -> list[TodoItem]:
        """Return a page of the items in one list, oldest first."""
        ...


class UserRepository(Protocol):
    def save(self, entity: User) -> User:
        """Persist a new user. Raise EmailAlreadyRegisteredError if the email is taken."""
        ...

    def get(self, entity_id: str) -> User | None:
        """Return the user, or None if it does not exist."""
        ...

    def get_by_email(self, email: str) -> User | None:
        """Return the user with this normalized email, or None."""
        ...


class RefreshTokenRepository(Protocol):
    def save(self, entity: RefreshToken) -> RefreshToken:
        """Persist a new token."""
        ...

    def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        """Return the token with this hash, or None."""
        ...

    def revoke(self, token_id: str, *, revoked_at: datetime) -> bool:
        """Atomically revoke one token. Return False if it was already revoked or is
        missing, so of several concurrent callers exactly one gets True."""
        ...

    def revoke_family(self, family_id: str, *, revoked_at: datetime) -> None:
        """Revoke every token in the family that is still active."""
        ...

    def delete_expired(self, *, before: datetime) -> int:
        """Delete tokens that expired before this time and return how many."""
        ...


class Database(Protocol):
    """A connected backend and the repositories it provides."""

    @property
    def users(self) -> UserRepository: ...

    @property
    def refresh_tokens(self) -> RefreshTokenRepository: ...

    @property
    def todo_lists(self) -> TodoListRepository: ...

    @property
    def todo_items(self) -> TodoItemRepository: ...

    def initialize(self) -> None:
        """Apply SQL migrations or create MongoDB indexes. Safe to call repeatedly."""
        ...

    def close(self) -> None:
        """Release connections."""
        ...
