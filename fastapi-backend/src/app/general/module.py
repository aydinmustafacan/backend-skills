from app.core.di import Container
from app.core.module import Module
from app.general.adapters import BasketShoppingList, TodoCheckoutListener
from app.shopping.basket.ports import CheckoutListener
from app.todos.ports import ShoppingList


class GeneralModule(Module):
    def configure(self, container: Container) -> None:
        # Configured after todos and shopping, so these replace their no-op defaults.
        container.bind(ShoppingList, BasketShoppingList)
        container.bind(CheckoutListener, TodoCheckoutListener)
