from app.core.errors import BadRequestError, ConcurrentModificationError, DuplicateError, NotFoundError
from app.core.retry import retry_on_conflict
from app.shopping.basket.model import Basket, BasketStatus
from app.shopping.basket.ports import CheckoutListener
from app.shopping.basket.repository import BasketRepository
from app.shopping.basket.schemas import AddBasketItem
from app.shopping.items.service import ItemService


class BasketService:
    def __init__(
        self,
        repository: BasketRepository,
        # Same module, other subdomain: a direct dependency on the catalog is fine.
        catalog: ItemService,
        checkout_listener: CheckoutListener,
    ) -> None:
        self._repository = repository
        self._catalog = catalog
        self._checkout_listener = checkout_listener

    async def open_basket(self, owner_id: str) -> Basket:
        """The owner's open basket, created on first use."""
        basket = await self._repository.find_open(owner_id)
        if basket is not None:
            return basket
        try:
            return await self._repository.insert(Basket(owner_id))
        except DuplicateError:
            # A concurrent request opened it first.
            basket = await self._repository.find_open(owner_id)
            if basket is None:
                raise ConcurrentModificationError() from None
            return basket

    async def add_item(self, owner_id: str, command: AddBasketItem) -> Basket:
        price = command.unit_price_cents
        if price is None:
            price = await self._catalog.price_of(command.name) or 0

        async def add() -> Basket:
            basket = await self.open_basket(owner_id)
            basket.add(command.name, command.quantity, price)
            return await self._repository.update(basket)

        return await retry_on_conflict(add)

    async def remove_item(self, owner_id: str, name: str) -> Basket:
        async def remove() -> Basket:
            basket = await self.open_basket(owner_id)
            if not basket.remove(name):
                raise NotFoundError("basket item")
            return await self._repository.update(basket)

        return await retry_on_conflict(remove)

    async def checkout(self, owner_id: str) -> Basket:
        """Checks out the open basket, then tells the checkout listener. The two are not one transaction:
        if the listener fails, the order stays checked out and the error is returned."""

        async def check_out() -> Basket:
            basket = await self.open_basket(owner_id)
            if not basket.items:
                raise BadRequestError("cannot check out an empty basket")
            basket.status = BasketStatus.CHECKED_OUT
            return await self._repository.update(basket)

        basket = await retry_on_conflict(check_out)
        await self._checkout_listener.basket_checked_out(basket)
        return basket

    async def orders(self, owner_id: str) -> list[Basket]:
        return await self._repository.find_checked_out(owner_id)
