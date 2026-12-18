from app.core.database import bind_repository
from app.core.di import Container
from app.core.module import Module
from app.shopping.basket.controller import BasketController
from app.shopping.basket.in_memory import InMemoryBasketRepository
from app.shopping.basket.ports import CheckoutListener, NoCheckoutListener
from app.shopping.basket.repository import BasketRepository
from app.shopping.basket.service import BasketService
from app.shopping.basket.sql import SqlBasketRepository
from app.shopping.items.controller import ItemController
from app.shopping.items.in_memory import InMemoryItemRepository
from app.shopping.items.repository import ItemRepository
from app.shopping.items.service import ItemService
from app.shopping.items.sql import SqlItemRepository


class ShoppingModule(Module):
    controllers = (ItemController, BasketController)

    def configure(self, container: Container) -> None:
        # items (catalog)
        bind_repository(container, ItemRepository, sql=SqlItemRepository, in_memory=InMemoryItemRepository)
        container.bind(ItemService)
        container.bind(ItemController)
        # basket
        bind_repository(
            container, BasketRepository, sql=SqlBasketRepository, in_memory=InMemoryBasketRepository
        )
        container.bind(BasketService)
        container.bind(BasketController)
        # port default: general replaces it
        container.bind(CheckoutListener, NoCheckoutListener)
