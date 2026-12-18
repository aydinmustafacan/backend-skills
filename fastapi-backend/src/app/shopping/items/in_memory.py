from copy import deepcopy
from uuid import UUID

from app.core.errors import DuplicateError
from app.shopping.items.model import Item
from app.shopping.items.repository import ItemRepository


class InMemoryItemRepository(ItemRepository):
    def __init__(self) -> None:
        self._items: dict[UUID, Item] = {}

    async def insert(self, item: Item) -> Item:
        if await self.find_by_name(item.name) is not None:
            raise DuplicateError()
        self._items[item.id] = deepcopy(item)
        return deepcopy(item)

    async def find_all(self) -> list[Item]:
        return sorted((deepcopy(item) for item in self._items.values()), key=lambda i: i.name)

    async def find(self, item_id: UUID) -> Item | None:
        return deepcopy(self._items.get(item_id))

    async def find_by_name(self, name: str) -> Item | None:
        return deepcopy(next((i for i in self._items.values() if i.name == name), None))

    async def update(self, item: Item) -> Item:
        self._items[item.id] = deepcopy(item)
        return deepcopy(item)

    async def delete(self, item_id: UUID) -> bool:
        return self._items.pop(item_id, None) is not None
