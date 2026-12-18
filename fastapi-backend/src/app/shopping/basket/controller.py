from app.core.web import Controller, delete, get, post
from app.security.guard import CurrentPrincipal
from app.shopping.basket.schemas import AddBasketItem, BasketResponse
from app.shopping.basket.service import BasketService


class BasketController(Controller):
    """The caller's own basket: the owner always comes from the access token."""

    prefix = "/shopping/basket"
    tags = ("shopping",)

    def __init__(self, baskets: BasketService) -> None:
        self._baskets = baskets

    @get()
    async def open_basket(self, principal: CurrentPrincipal) -> BasketResponse:
        return BasketResponse.model_validate(await self._baskets.open_basket(principal.user_id))

    @post("/items")
    async def add_item(self, body: AddBasketItem, principal: CurrentPrincipal) -> BasketResponse:
        return BasketResponse.model_validate(await self._baskets.add_item(principal.user_id, body))

    @delete("/items/{name}")
    async def remove_item(self, name: str, principal: CurrentPrincipal) -> BasketResponse:
        basket = await self._baskets.remove_item(principal.user_id, name)
        return BasketResponse.model_validate(basket)

    @post("/checkout")
    async def checkout(self, principal: CurrentPrincipal) -> BasketResponse:
        return BasketResponse.model_validate(await self._baskets.checkout(principal.user_id))

    @get("/orders")
    async def orders(self, principal: CurrentPrincipal) -> list[BasketResponse]:
        orders = await self._baskets.orders(principal.user_id)
        return [BasketResponse.model_validate(order) for order in orders]
