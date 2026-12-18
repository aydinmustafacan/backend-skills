from abc import ABC, abstractmethod
from uuid import UUID

from app.shopping.items.model import Item


class ItemRepository(ABC):
    @abstractmethod
    async def insert(self, item: Item) -> Item:
        """Raises DuplicateError when the name is taken (a unique index in a database)."""

    @abstractmethod
    async def find_all(self) -> list[Item]: ...

    @abstractmethod
    async def find(self, item_id: UUID) -> Item | None: ...

    @abstractmethod
    async def find_by_name(self, name: str) -> Item | None: ...

    @abstractmethod
    async def update(self, item: Item) -> Item: ...

    @abstractmethod
    async def delete(self, item_id: UUID) -> bool:
        """Whether the item existed."""
