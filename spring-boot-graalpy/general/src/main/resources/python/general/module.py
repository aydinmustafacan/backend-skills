from general.adapters import BasketShoppingList, TodoCheckoutListener
from shopping.basket.ports.checkout_listener import CheckoutListener
from todos.ports import ShoppingList

DEPENDS = ("todos", "shopping")


def configure(container):
    # Configured after todos and shopping, so these replace their no-op defaults.
    container.bind(ShoppingList, BasketShoppingList)
    container.bind(CheckoutListener, TodoCheckoutListener)


WARMUP = (
    ("POST", "/todos", {"owner_id": 2, "title": "Milk", "tags": ["shopping"], "quantity": 2}),
    ("POST", "/baskets/2/items", {"name": "Milk", "quantity": 1, "unit_price": 1.2}),
    ("POST", "/baskets/2/checkout", None),
)
