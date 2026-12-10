from core import ConflictError, DuplicateKeyError, NotFoundError, ValidationError
from shopping.items.models.item import Item, normalise_name
from shopping.items.repositories.item_repository import ItemRepository


class ItemService:
    def __init__(self, items: ItemRepository):
        self._items = items

    def create(self, name: str, unit_price: float) -> Item:
        name = normalise_name(name)
        if not name:
            raise ValidationError("item name must not be empty")
        _check_price(unit_price)
        try:
            return self._items.save(Item(name, unit_price))
        except DuplicateKeyError:
            raise ConflictError(f"item '{name}' already exists") from None

    def get(self, item_id: int) -> Item:
        item = self._items.find(item_id)
        if item is None:
            raise NotFoundError.of("item", item_id)
        return item

    def list_all(self) -> list[Item]:
        return self._items.find_all()

    def reprice(self, item_id: int, unit_price: float) -> Item:
        _check_price(unit_price)
        item = self.get(item_id)
        item.unit_price = unit_price
        return self._items.save(item)

    def remove(self, item_id: int) -> None:
        if not self._items.delete(item_id):
            raise NotFoundError.of("item", item_id)

    def price_of(self, name: str) -> float | None:
        """Catalog price for an item name, or None if the catalog does not know it."""
        item = self._items.find_by_name(name)
        return None if item is None else item.unit_price


def _check_price(unit_price: float) -> None:
    if unit_price < 0:
        raise ValidationError("unit_price must not be negative")
