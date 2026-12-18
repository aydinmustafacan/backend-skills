from copy import deepcopy
from uuid import UUID

from app.core.errors import ConcurrentModificationError, DuplicateError
from app.shopping.basket.model import Basket, BasketStatus
from app.shopping.basket.repository import BasketRepository


class InMemoryBasketRepository(BasketRepository):
    def __init__(self) -> None:
        self._baskets: dict[UUID, Basket] = {}

    async def find_open(self, owner_id: str) -> Basket | None:
        return deepcopy(self._open(owner_id))

    async def insert(self, basket: Basket) -> Basket:
        if basket.status is BasketStatus.OPEN and self._open(basket.owner_id) is not None:
            raise DuplicateError("an open basket already exists")
        self._baskets[basket.id] = deepcopy(basket)
        return deepcopy(basket)

    async def update(self, basket: Basket) -> Basket:
        stored = self._baskets.get(basket.id)
        if stored is None or stored.version != basket.version:
            raise ConcurrentModificationError()
        saved = deepcopy(basket)
        saved.version += 1
        self._baskets[basket.id] = saved
        return deepcopy(saved)

    async def find_checked_out(self, owner_id: str) -> list[Basket]:
        return [
            deepcopy(b)
            for b in self._baskets.values()
            if b.owner_id == owner_id and b.status is BasketStatus.CHECKED_OUT
        ]

    def _open(self, owner_id: str) -> Basket | None:
        return next(
            (b for b in self._baskets.values() if b.owner_id == owner_id and b.status is BasketStatus.OPEN),
            None,
        )
