import asyncio

import pytest

from app.core.errors import ConcurrentModificationError, NotFoundError
from app.core.retry import ATTEMPTS, retry_on_conflict


def test_a_conflict_is_retried_until_the_operation_succeeds() -> None:
    calls = 0

    async def operation() -> str:
        nonlocal calls
        calls += 1
        if calls < 3:
            raise ConcurrentModificationError()
        return "saved"

    assert asyncio.run(retry_on_conflict(operation)) == "saved"


def test_the_conflict_propagates_after_the_last_attempt() -> None:
    calls = 0

    async def operation() -> None:
        nonlocal calls
        calls += 1
        raise ConcurrentModificationError()

    with pytest.raises(ConcurrentModificationError):
        asyncio.run(retry_on_conflict(operation))
    assert calls == ATTEMPTS


def test_other_errors_are_not_retried() -> None:
    calls = 0

    async def operation() -> None:
        nonlocal calls
        calls += 1
        raise NotFoundError("basket")

    with pytest.raises(NotFoundError):
        asyncio.run(retry_on_conflict(operation))
    assert calls == 1
