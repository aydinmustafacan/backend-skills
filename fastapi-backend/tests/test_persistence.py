"""PostgreSQL-specific behaviour: migrations, configuration and concurrency against a real database."""

import asyncio
from collections.abc import Awaitable, Callable

import pytest
from alembic import command

from app.core.database import Database
from app.core.di import Container
from app.main import create_app
from app.shopping.basket.repository import BasketRepository
from app.shopping.basket.schemas import AddBasketItem
from app.shopping.basket.service import BasketService
from app.todos.lists.service import TodoListService
from tests.conftest import ENVIRONMENT, alembic_config, empty_tables


def run_against_postgres[T](postgres_url: str, work: Callable[[Container], Awaitable[T]]) -> T:
    """Runs ``work`` on a fresh app's container in one event loop, then closes the connection pool."""
    empty_tables(postgres_url)
    container: Container = create_app({**ENVIRONMENT, "DATABASE_URL": postgres_url}).state.container

    async def run() -> T:
        try:
            return await work(container)
        finally:
            await container.resolve(Database).dispose()

    return asyncio.run(run())


def test_the_migrations_match_the_models(postgres_url: str) -> None:
    # Fails when a model changed without a migration: run `alembic revision --autogenerate`.
    command.check(alembic_config(postgres_url))


def test_concurrent_adds_to_one_basket_are_all_kept(postgres_url: str) -> None:
    async def add_concurrently(container: Container) -> int:
        baskets = container.resolve(BasketService)
        await asyncio.gather(
            *(baskets.add_item("ada", AddBasketItem(name="Coffee", quantity=1)) for _ in range(10))
        )
        return (await baskets.open_basket("ada")).item_count

    assert run_against_postgres(postgres_url, add_concurrently) == 10


def test_concurrent_first_visits_open_one_basket(postgres_url: str) -> None:
    async def open_concurrently(container: Container) -> set[object]:
        baskets = container.resolve(BasketService)
        opened = await asyncio.gather(*(baskets.open_basket("ada") for _ in range(10)))
        stored = await container.resolve(BasketRepository).find_open("ada")
        assert stored is not None
        return {basket.id for basket in opened} | {stored.id}

    assert len(run_against_postgres(postgres_url, open_concurrently)) == 1


def test_concurrent_checkouts_create_one_inbox(postgres_url: str) -> None:
    async def inbox_concurrently(container: Container) -> set[object]:
        lists = container.resolve(TodoListService)
        inboxes = await asyncio.gather(*(lists.inbox("ada") for _ in range(10)))
        return {inbox.id for inbox in inboxes}

    assert len(run_against_postgres(postgres_url, inbox_concurrently)) == 1


@pytest.mark.parametrize(
    "url",
    ["postgresql://user@localhost/app", "mysql+aiomysql://user@localhost/app", "not a url"],
    ids=["sync-driver", "not-postgres", "garbage"],
)
def test_an_unusable_database_url_stops_the_boot_without_echoing_it(url: str) -> None:
    with pytest.raises(ValueError, match="DATABASE_URL") as error:
        create_app({**ENVIRONMENT, "DATABASE_URL": url})

    assert url not in str(error.value)
