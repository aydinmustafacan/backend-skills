from shopping.basket.controllers.basket_controller import BasketController
from shopping.basket.ports.checkout_listener import CheckoutListener, NoCheckoutListener
from shopping.basket.repositories.basket_repository import BasketRepository
from shopping.basket.services.basket_service import BasketService


def configure(container):
    container.bind(BasketRepository).bind(BasketService).bind(BasketController)
    container.bind(CheckoutListener, NoCheckoutListener)  # default; general overrides it with an adapter


CONTROLLERS = (BasketController,)

INDEXES = (
    # at most one open basket per owner, even when two requests create it at the same time
    ("baskets", {"owner_id": 1}, {"unique": True, "partial": {"status": "open"}}),
    ("baskets", {"owner_id": 1, "status": 1}, {}),
)

WARMUP = (
    ("POST", "/baskets/1/items", {"name": "Coffee", "quantity": 2}),                   # catalog price
    ("POST", "/baskets/1/items", {"name": "Tea", "quantity": 1, "unit_price": 3.25}),
    ("DELETE", "/baskets/1/items/tea", None),
    ("GET", "/baskets/1", None),
    ("POST", "/baskets/1/checkout", None),
    ("GET", "/baskets/1/orders", None),
)
