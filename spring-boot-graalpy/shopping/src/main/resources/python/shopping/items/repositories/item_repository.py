from core import Repository
from shopping.items.models.item import Item, normalise_name


class ItemRepository(Repository[Item]):
    collection = "items"

    def find_by_name(self, name: str) -> Item | None:
        return next(iter(self.find_all(name=normalise_name(name))), None)
