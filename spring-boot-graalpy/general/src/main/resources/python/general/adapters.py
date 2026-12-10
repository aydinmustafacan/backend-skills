from core import Lazy
from shopping.basket.models.basket import Basket
from shopping.basket.ports.checkout_listener import CheckoutListener
from shopping.basket.services.basket_service import BasketService
from todos.ports import ShoppingList
from todos.service import TodoService


class BasketShoppingList(ShoppingList):
    """todos' ShoppingList port -> shopping: a "shopping" todo puts its item in the owner's basket,
    at the catalog price if the catalog knows the item.

    Lazy breaks the cycle BasketService -> CheckoutListener -> TodoService -> ShoppingList -> BasketService.
    """

    def __init__(self, baskets: Lazy[BasketService]):
        self._baskets = baskets

    def add(self, owner_id: int, item: str, quantity: int) -> None:
        self._baskets.get().add_item(owner_id, item, quantity)


class TodoCheckoutListener(CheckoutListener):
    """shopping's CheckoutListener port -> todos: a checkout creates a todo to pick up the order."""

    def __init__(self, todos: TodoService):
        self._todos = todos

    def basket_checked_out(self, basket: Basket) -> None:
        count = sum(i.quantity for i in basket.items)
        self._todos.create(basket.owner_id, f"Pick up order #{basket.id} ({count} items, {basket.total:.2f})",
                           tags=["order"])
