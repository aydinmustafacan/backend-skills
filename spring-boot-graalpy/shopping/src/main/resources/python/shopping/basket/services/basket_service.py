from core import DuplicateKeyError, NotFoundError, ValidationError, retry_on_conflict
from shopping.basket.models.basket import CHECKED_OUT, Basket, BasketItem
from shopping.basket.ports.checkout_listener import CheckoutListener
from shopping.basket.repositories.basket_repository import BasketRepository
from shopping.items.services.item_service import ItemService


class BasketService:
    def __init__(self, baskets: BasketRepository, catalog: ItemService, checkout_listener: CheckoutListener):
        self._baskets = baskets
        self._catalog = catalog  # same module, different subdomain: a direct dependency is fine
        self._checkout_listener = checkout_listener

    def open_basket(self, owner_id: int) -> Basket:
        """The owner's open basket, created on first use."""
        basket = self._baskets.find_open(owner_id)
        if basket:
            return basket
        try:
            return self._baskets.save(Basket(owner_id))
        except DuplicateKeyError:  # a concurrent request created it first
            return self._baskets.find_open(owner_id)

    @retry_on_conflict()
    def add_item(self, owner_id: int, name: str, quantity: int, unit_price: float | None = None) -> Basket:
        """Without a unit_price the catalog price is used (0.0 for items the catalog does not know)."""
        name = name.strip()
        if not name:
            raise ValidationError("item name must not be empty")
        if quantity <= 0:
            raise ValidationError("quantity must be positive")
        if unit_price is not None and unit_price < 0:
            raise ValidationError("unit_price must not be negative")
        if unit_price is None:
            unit_price = self._catalog.price_of(name) or 0.0
        basket = self.open_basket(owner_id)
        item = basket.item(name)
        if item:
            item.quantity += quantity
            item.unit_price = unit_price or item.unit_price  # a priced add fills in an unpriced item
        else:
            basket.items.append(BasketItem(name, quantity, unit_price))
        basket.recalculate()
        return self._baskets.save(basket)

    @retry_on_conflict()
    def remove_item(self, owner_id: int, name: str) -> Basket:
        basket = self.open_basket(owner_id)
        item = basket.item(name)
        if item is None:
            raise NotFoundError.of("item", name)
        basket.items.remove(item)
        basket.recalculate()
        return self._baskets.save(basket)

    @retry_on_conflict()
    def checkout(self, owner_id: int) -> Basket:
        basket = self.open_basket(owner_id)
        if not basket.items:
            raise ValidationError("cannot check out an empty basket")
        basket.status = CHECKED_OUT
        self._baskets.save(basket)
        self._checkout_listener.basket_checked_out(basket)
        return basket

    def orders(self, owner_id: int) -> list[Basket]:
        return self._baskets.find_all(owner_id=owner_id, status=CHECKED_OUT)
