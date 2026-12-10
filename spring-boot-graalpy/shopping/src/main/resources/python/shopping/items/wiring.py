from shopping.items.controllers.item_controller import ItemController
from shopping.items.repositories.item_repository import ItemRepository
from shopping.items.services.item_service import ItemService


def configure(container):
    container.bind(ItemRepository).bind(ItemService).bind(ItemController)


CONTROLLERS = (ItemController,)

INDEXES = (
    ("items", {"name": 1}, {"unique": True}),
)

WARMUP = (
    ("POST", "/items", {"name": "Coffee", "unit_price": 7.5}),   # 201 first, then 409
    ("GET", "/items", None),
    ("GET", "/items/1", None),
    ("PUT", "/items/1", {"unit_price": 7.0}),
)
