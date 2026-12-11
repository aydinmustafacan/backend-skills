"""The behaviour every `Database` implementation must provide."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from tests.conftest import unique_email
from todo_app.domain.entity import new_id
from todo_app.domain.errors import EmailAlreadyRegisteredError
from todo_app.domain.refresh_token import RefreshToken
from todo_app.domain.todo_item import TodoItem
from todo_app.domain.todo_list import TodoList
from todo_app.domain.user import User
from todo_app.repositories.protocols import Database

T0 = datetime(2026, 1, 1, 12, 0, 0, 123000, tzinfo=UTC)


def make_list(owner_id: str, *, created_at: datetime = T0) -> TodoList:
    return TodoList(
        id=new_id(),
        owner_id=owner_id,
        name="Groceries",
        created_at=created_at,
        updated_at=created_at,
    )


def make_item(list_id: str, *, created_at: datetime = T0) -> TodoItem:
    return TodoItem(
        id=new_id(),
        list_id=list_id,
        title="Milk",
        description="Semi-skimmed",
        created_at=created_at,
        updated_at=created_at,
    )


def test_list_round_trips_unchanged(database: Database, owner: User) -> None:
    todo_list = make_list(owner.id)
    assert database.todo_lists.save(todo_list) == todo_list

    stored = database.todo_lists.get(todo_list.id)

    assert stored == todo_list
    assert stored is not None
    assert stored.created_at.utcoffset() == timedelta(0)


def test_item_round_trips_unchanged(database: Database, owner: User) -> None:
    todo_list = make_list(owner.id)
    database.todo_lists.save(todo_list)
    item = make_item(todo_list.id)
    assert database.todo_items.save(item) == item

    assert database.todo_items.get(item.id) == item


def test_get_returns_none_when_missing(database: Database) -> None:
    assert database.todo_lists.get("missing") is None
    assert database.todo_items.get("missing") is None


def test_update_overwrites_stored_entity(database: Database, owner: User) -> None:
    todo_list = make_list(owner.id)
    database.todo_lists.save(todo_list)
    item = make_item(todo_list.id)
    database.todo_items.save(item)
    changed = replace(item, title="Oat milk", description=None, completed=True)

    assert database.todo_items.update(changed) == changed
    assert database.todo_items.get(item.id) == changed


def test_update_returns_updated_list(database: Database, owner: User) -> None:
    todo_list = make_list(owner.id)
    database.todo_lists.save(todo_list)
    changed = replace(todo_list, name="Shopping")

    assert database.todo_lists.update(changed) == changed
    assert database.todo_lists.get(todo_list.id) == changed


def test_update_reports_missing_entity(database: Database, owner: User) -> None:
    assert database.todo_lists.update(make_list(owner.id)) is None
    assert database.todo_items.update(make_item("missing")) is None


def test_delete_reports_whether_entity_existed(database: Database, owner: User) -> None:
    todo_list = make_list(owner.id)
    database.todo_lists.save(todo_list)

    assert database.todo_lists.delete(todo_list.id) is True
    assert database.todo_lists.delete(todo_list.id) is False


def test_deleting_list_removes_only_its_items(database: Database, owner: User) -> None:
    doomed, kept = make_list(owner.id), make_list(owner.id)
    database.todo_lists.save(doomed)
    database.todo_lists.save(kept)
    doomed_item, kept_item = make_item(doomed.id), make_item(kept.id)
    database.todo_items.save(doomed_item)
    database.todo_items.save(kept_item)

    database.todo_lists.delete(doomed.id)

    assert database.todo_items.get(doomed_item.id) is None
    assert database.todo_items.get(kept_item.id) == kept_item


def test_lists_are_paged_oldest_first(database: Database, owner: User) -> None:
    newest = make_list(owner.id, created_at=T0 + timedelta(hours=2))
    middle = make_list(owner.id, created_at=T0 + timedelta(hours=1))
    oldest = make_list(owner.id, created_at=T0)
    for todo_list in (newest, middle, oldest):
        database.todo_lists.save(todo_list)

    assert database.todo_lists.list_by_owner(owner.id, limit=2, offset=0) == [oldest, middle]
    assert database.todo_lists.list_by_owner(owner.id, limit=2, offset=2) == [newest]


def test_items_are_paged_within_their_list(database: Database, owner: User) -> None:
    todo_list, other_list = make_list(owner.id), make_list(owner.id)
    database.todo_lists.save(todo_list)
    database.todo_lists.save(other_list)
    newest = make_item(todo_list.id, created_at=T0 + timedelta(hours=1))
    oldest = make_item(todo_list.id, created_at=T0)
    for item in (newest, oldest, make_item(other_list.id)):
        database.todo_items.save(item)

    assert database.todo_items.list_by_todo_list(todo_list.id, limit=10, offset=0) == [
        oldest,
        newest,
    ]
    assert database.todo_items.list_by_todo_list(todo_list.id, limit=1, offset=1) == [newest]


def test_initialize_is_idempotent(database: Database) -> None:
    database.initialize()


def make_token(user_id: str, *, family_id: str = "", expires_at: datetime = T0) -> RefreshToken:
    return RefreshToken(
        id=new_id(),
        user_id=user_id,
        family_id=family_id or new_id(),
        token_hash=new_id(),
        expires_at=expires_at,
        created_at=T0,
        updated_at=T0,
    )


def test_user_round_trips_unchanged(database: Database) -> None:
    user = User.create(email=unique_email(), password_hash="hash")

    assert database.users.save(user) == user
    assert database.users.get(user.id) == user
    assert database.users.get_by_email(user.email) == user


def test_user_lookups_return_none_when_missing(database: Database) -> None:
    assert database.users.get("missing") is None
    assert database.users.get_by_email(unique_email()) is None


def test_duplicate_email_is_rejected(database: Database, owner: User) -> None:
    duplicate = User.create(email=owner.email, password_hash="hash")

    with pytest.raises(EmailAlreadyRegisteredError):
        database.users.save(duplicate)


def test_get_owned_is_scoped_to_the_owner(database: Database, owner: User) -> None:
    other = database.users.save(User.create(email=unique_email(), password_hash="hash"))
    todo_list = make_list(owner.id)
    database.todo_lists.save(todo_list)

    assert database.todo_lists.get_owned(todo_list.id, owner.id) == todo_list
    assert database.todo_lists.get_owned(todo_list.id, other.id) is None


def test_list_by_owner_excludes_other_owners(database: Database, owner: User) -> None:
    other = database.users.save(User.create(email=unique_email(), password_hash="hash"))
    mine = make_list(owner.id)
    database.todo_lists.save(mine)
    database.todo_lists.save(make_list(other.id))

    assert database.todo_lists.list_by_owner(owner.id, limit=10, offset=0) == [mine]


def test_refresh_token_round_trips_unchanged(database: Database, owner: User) -> None:
    token = make_token(owner.id)

    assert database.refresh_tokens.save(token) == token
    assert database.refresh_tokens.get_by_hash(token.token_hash) == token


def test_get_by_hash_returns_none_when_missing(database: Database) -> None:
    assert database.refresh_tokens.get_by_hash("missing") is None


def test_revoke_succeeds_exactly_once(database: Database, owner: User) -> None:
    token = make_token(owner.id)
    database.refresh_tokens.save(token)
    later = T0 + timedelta(minutes=1)

    assert database.refresh_tokens.revoke(token.id, revoked_at=later) is True
    assert database.refresh_tokens.revoke(token.id, revoked_at=later) is False
    assert database.refresh_tokens.revoke("missing", revoked_at=later) is False

    stored = database.refresh_tokens.get_by_hash(token.token_hash)
    assert stored is not None
    assert stored.revoked_at == later


def test_revoke_family_leaves_other_families_and_earlier_revocations(
    database: Database, owner: User
) -> None:
    family = new_id()
    spent, active = make_token(owner.id, family_id=family), make_token(owner.id, family_id=family)
    unrelated = make_token(owner.id)
    for token in (spent, active, unrelated):
        database.refresh_tokens.save(token)
    first, second = T0 + timedelta(minutes=1), T0 + timedelta(minutes=2)
    database.refresh_tokens.revoke(spent.id, revoked_at=first)

    database.refresh_tokens.revoke_family(family, revoked_at=second)

    def revoked_at(token: RefreshToken) -> datetime | None:
        stored = database.refresh_tokens.get_by_hash(token.token_hash)
        assert stored is not None
        return stored.revoked_at

    assert revoked_at(spent) == first
    assert revoked_at(active) == second
    assert revoked_at(unrelated) is None


def test_delete_expired_keeps_live_tokens(database: Database, owner: User) -> None:
    expired = make_token(owner.id, expires_at=T0 - timedelta(days=3650))
    live = make_token(owner.id, expires_at=T0 + timedelta(days=3650))
    database.refresh_tokens.save(expired)
    database.refresh_tokens.save(live)

    assert database.refresh_tokens.delete_expired(before=T0 - timedelta(days=1)) >= 1

    assert database.refresh_tokens.get_by_hash(expired.token_hash) is None
    assert database.refresh_tokens.get_by_hash(live.token_hash) == live
