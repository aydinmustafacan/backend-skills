from uuid import uuid4

import pytest

from core.exceptions import ValidationError
from todos.domain import MAX_TITLE_LENGTH, TodoItemNotFound, TodoListNotFound
from todos.repositories.in_memory_todo_item_repository import InMemoryTodoItemRepository
from todos.repositories.in_memory_todo_list_repository import InMemoryTodoListRepository
from todos.repositories.in_memory_todo_store import InMemoryTodoStore
from todos.services.todo_item_service import TodoItemService
from todos.services.todo_list_service import TodoListService

ALICE, BOB = uuid4(), uuid4()


@pytest.fixture
def lists():
    return TodoListService(InMemoryTodoListRepository(store := InMemoryTodoStore())), store


@pytest.fixture
def list_service(lists):
    return lists[0]


@pytest.fixture
def item_service(lists):
    service, store = lists
    return TodoItemService(InMemoryTodoItemRepository(store), service)


def test_owner_sees_only_their_lists(list_service):
    mine = list_service.create(ALICE, "Mine")
    list_service.create(BOB, "Theirs")
    assert list_service.list_for_owner(ALICE) == [mine]


@pytest.mark.parametrize("title", ["", "   ", "x" * (MAX_TITLE_LENGTH + 1)])
def test_invalid_titles_are_rejected(list_service, title):
    with pytest.raises(ValidationError):
        list_service.create(ALICE, title)


def test_titles_are_trimmed(list_service):
    assert list_service.create(ALICE, "  Groceries ").title == "Groceries"


def test_rename_changes_title_and_timestamp(list_service):
    original = list_service.create(ALICE, "Old")
    renamed = list_service.rename(ALICE, original.id, "New")
    assert renamed.title == "New"
    assert renamed.updated_at >= original.updated_at
    assert list_service.get_for_owner(ALICE, original.id) == renamed


def test_foreign_list_looks_missing(list_service):
    theirs = list_service.create(BOB, "Theirs")
    for action in (
        lambda: list_service.get_for_owner(ALICE, theirs.id),
        lambda: list_service.rename(ALICE, theirs.id, "Hacked"),
        lambda: list_service.delete(ALICE, theirs.id),
    ):
        with pytest.raises(TodoListNotFound):
            action()
    assert list_service.get_for_owner(BOB, theirs.id).title == "Theirs"


def test_items_start_incomplete_and_can_be_completed(list_service, item_service):
    todo_list = list_service.create(ALICE, "List")
    item = item_service.create(ALICE, todo_list.id, "Milk")
    assert item.completed is False

    updated = item_service.update(ALICE, todo_list.id, item.id, completed=True)
    assert updated.completed is True
    assert updated.title == "Milk"


def test_item_can_be_reopened(list_service, item_service):
    todo_list = list_service.create(ALICE, "List")
    item = item_service.create(ALICE, todo_list.id, "Milk")
    item_service.update(ALICE, todo_list.id, item.id, completed=True)
    assert item_service.update(ALICE, todo_list.id, item.id, completed=False).completed is False


def test_foreign_list_blocks_every_item_operation(list_service, item_service):
    theirs = list_service.create(BOB, "Theirs")
    item = item_service.create(BOB, theirs.id, "Secret")
    for action in (
        lambda: item_service.list_for_list(ALICE, theirs.id),
        lambda: item_service.create(ALICE, theirs.id, "Injected"),
        lambda: item_service.get(ALICE, theirs.id, item.id),
        lambda: item_service.update(ALICE, theirs.id, item.id, title="Hacked"),
        lambda: item_service.delete(ALICE, theirs.id, item.id),
    ):
        with pytest.raises(TodoListNotFound):
            action()
    assert item_service.list_for_list(BOB, theirs.id) == [item]


def test_item_is_not_reachable_through_my_own_list(list_service, item_service):
    mine = list_service.create(ALICE, "Mine")
    theirs = list_service.create(BOB, "Theirs")
    item = item_service.create(BOB, theirs.id, "Secret")
    with pytest.raises(TodoItemNotFound):
        item_service.get(ALICE, mine.id, item.id)
