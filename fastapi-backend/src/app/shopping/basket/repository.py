from abc import ABC, abstractmethod

from app.shopping.basket.model import Basket


class BasketRepository(ABC):
    @abstractmethod
    async def find_open(self, owner_id: str) -> Basket | None: ...

    @abstractmethod
    async def insert(self, basket: Basket) -> Basket:
        """Raises DuplicateError if the owner already has an open basket (a partial unique index)."""

    @abstractmethod
    async def update(self, basket: Basket) -> Basket:
        """Writes only if the stored version is ``basket.version``, then increments it. Otherwise raises
        ConcurrentModificationError."""

    @abstractmethod
    async def find_checked_out(self, owner_id: str) -> list[Basket]: ...
