"""One behavioural suite, run against every repository implementation.

Adding a store (MongoDB, say) means adding one entry to `backend` below. If this
suite passes, services and controllers will work on the new store unchanged.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from config.container import _REPOSITORY_BACKENDS as BACKENDS
from config.container import build_container
from todos.domain import TodoItem, TodoList
from users.domain import User, UsernameAlreadyTaken


@pytest.fixture(params=sorted(BACKENDS))
def repos(request):
    if request.param == "django":
        request.getfixturevalue("db")
    return BACKENDS[request.param]()


@pytest.fixture
def owner(repos):
    user = User.create(f"owner-{uuid4().hex[:8]}", "hash")
    repos.users.add(user)
    return user


@pytest.fixture
def todo_list(repos, owner):
    entity = TodoList.create(owner.id, "List")
    repos.todo_lists.add(entity)
    return entity


def test_user_round_trip(repos, owner):
    assert repos.users.find_by_id(owner.id) == owner
    assert repos.users.find_by_username(owner.username) == owner


def test_missing_user_is_none(repos):
    assert repos.users.find_by_id(uuid4()) is None
    assert repos.users.find_by_username("ghost") is None


def test_duplicate_username_raises_domain_error(repos, owner):
    with pytest.raises(UsernameAlreadyTaken):
        repos.users.add(User.create(owner.username, "hash"))


def test_list_round_trip(repos, todo_list):
    assert repos.todo_lists.find_by_id(todo_list.id) == todo_list


def test_list_update(repos, todo_list):
    renamed = todo_list.renamed("Renamed")
    repos.todo_lists.update(renamed)
    assert repos.todo_lists.find_by_id(todo_list.id) == renamed


def test_lists_are_scoped_to_owner_oldest_first(repos, owner):
    other = User.create(f"other-{uuid4().hex[:8]}", "hash")
    repos.users.add(other)
    now = datetime.now(UTC)
    newer = replace(TodoList.create(owner.id, "Newer"), created_at=now)
    older = replace(TodoList.create(owner.id, "Older"), created_at=now - timedelta(hours=1))
    for entity in (newer, older, TodoList.create(other.id, "Other")):
        repos.todo_lists.add(entity)
    assert repos.todo_lists.list_by_owner(owner.id) == [older, newer]


def test_item_round_trip_and_update(repos, todo_list):
    item = TodoItem.create(todo_list.id, "Item")
    repos.todo_items.add(item)
    assert repos.todo_items.find_by_id(item.id) == item

    changed = item.changed(title="Changed", completed=True)
    repos.todo_items.update(changed)
    assert repos.todo_items.find_by_id(item.id) == changed


def test_items_are_scoped_to_list_oldest_first(repos, owner, todo_list):
    other_list = TodoList.create(owner.id, "Other")
    repos.todo_lists.add(other_list)
    now = datetime.now(UTC)
    newer = replace(TodoItem.create(todo_list.id, "Newer"), created_at=now)
    older = replace(TodoItem.create(todo_list.id, "Older"), created_at=now - timedelta(hours=1))
    for entity in (newer, older, TodoItem.create(other_list.id, "Other")):
        repos.todo_items.add(entity)
    assert repos.todo_items.list_by_list(todo_list.id) == [older, newer]


def test_item_delete(repos, todo_list):
    item = TodoItem.create(todo_list.id, "Item")
    repos.todo_items.add(item)
    repos.todo_items.delete(item.id)
    assert repos.todo_items.find_by_id(item.id) is None


def test_deleting_a_list_deletes_only_its_items(repos, owner, todo_list):
    survivor_list = TodoList.create(owner.id, "Survivor")
    repos.todo_lists.add(survivor_list)
    doomed = TodoItem.create(todo_list.id, "Doomed")
    survivor = TodoItem.create(survivor_list.id, "Survivor")
    repos.todo_items.add(doomed)
    repos.todo_items.add(survivor)

    repos.todo_lists.delete(todo_list.id)

    assert repos.todo_lists.find_by_id(todo_list.id) is None
    assert repos.todo_items.find_by_id(doomed.id) is None
    assert repos.todo_items.find_by_id(survivor.id) == survivor


def test_unknown_backend_is_a_clear_error():
    from django.core.exceptions import ImproperlyConfigured

    with pytest.raises(ImproperlyConfigured, match="REPOSITORY_BACKEND"):
        build_container("cassandra")
