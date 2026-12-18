import asyncio
import random
from collections.abc import Awaitable, Callable

from app.core.errors import ConcurrentModificationError

ATTEMPTS = 8


async def retry_on_conflict[T](operation: Callable[[], Awaitable[T]]) -> T:
    """Run a read-modify-write ``operation`` again while it raises ``ConcurrentModificationError``, with a
    short, jittered, growing delay between attempts. After the last attempt the conflict propagates (409)."""
    for attempt in range(1, ATTEMPTS):
        try:
            return await operation()
        except ConcurrentModificationError:
            await asyncio.sleep(attempt * random.random() / 1000)
    return await operation()
