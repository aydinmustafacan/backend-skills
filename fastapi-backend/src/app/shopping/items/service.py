from uuid import UUID

from app.core.errors import DuplicateError, NotFoundError
from app.shopping.items.model import Item, normalise_name
from app.shopping.items.repository import ItemRepository
from app.shopping.items.schemas import CreateItem, RepriceItem


class ItemService:
    def __init__(self, repository: ItemRepository) -> None:
        self._repository = repository

    async def find_all(self) -> list[Item]:
        return await self._repository.find_all()

    async def get(self, item_id: UUID) -> Item:
        item = await self._repository.find(item_id)
        if item is None:
            raise NotFoundError("item")
        return item

    async def create(self, command: CreateItem) -> Item:
        name = normalise_name(command.name)
        try:
            return await self._repository.insert(Item(name, command.unit_price_cents))
        except DuplicateError:
            raise DuplicateError(f"item '{name}' already exists") from None

    async def reprice(self, item_id: UUID, command: RepriceItem) -> Item:
        item = await self.get(item_id)
        item.unit_price_cents = command.unit_price_cents
        return await self._repository.update(item)

    async def remove(self, item_id: UUID) -> None:
        if not await self._repository.delete(item_id):
            raise NotFoundError("item")

    async def price_of(self, name: str) -> int | None:
        """The catalog price of an item, or None when the catalog does not know it."""
        item = await self._repository.find_by_name(normalise_name(name))
        return item.unit_price_cents if item is not None else None
