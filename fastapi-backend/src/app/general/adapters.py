from app.core.di import Lazy
from app.shopping.basket.model import Basket
from app.shopping.basket.ports import CheckoutListener
from app.shopping.basket.schemas import AddBasketItem
from app.shopping.basket.service import BasketService
from app.todos.items.schemas import CreateTodoItem
from app.todos.items.service import TodoItemService
from app.todos.lists.service import TodoListService
from app.todos.ports import ShoppingList


class BasketShoppingList(ShoppingList):
    """todos' ``ShoppingList`` port -> shopping: a ``shopping`` todo puts its item in the owner's basket, at
    the catalog price when the catalog knows the item.

    ``Lazy`` breaks the cycle
    BasketService -> CheckoutListener -> TodoItemService -> ShoppingList -> BasketService.
    """

    def __init__(self, baskets: Lazy[BasketService]) -> None:
        self._baskets = baskets

    async def add(self, owner_id: str, item: str, quantity: int) -> None:
        await self._baskets.get().add_item(owner_id, AddBasketItem(name=item, quantity=quantity))


class TodoCheckoutListener(CheckoutListener):
    """shopping's ``CheckoutListener`` port -> todos: a checkout puts a "Pick up order" todo in the owner's
    Inbox list."""

    def __init__(self, lists: TodoListService, items: TodoItemService) -> None:
        self._lists = lists
        self._items = items

    async def basket_checked_out(self, basket: Basket) -> None:
        inbox = await self._lists.inbox(basket.owner_id)
        total = basket.total_cents
        todo = CreateTodoItem(
            title=f"Pick up order {basket.id}",
            description=f"{basket.item_count} items, total {total // 100}.{total % 100:02d}",
            tags=["order"],
        )
        await self._items.create(basket.owner_id, inbox.id, todo)
