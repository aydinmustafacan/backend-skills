from core import Controller, Request, delete, get, post
from security import Principal, requires
from shopping.basket.services.basket_service import BasketService


class BasketController(Controller):
    prefix = "/baskets/{owner_id}"

    def __init__(self, baskets: BasketService):
        self._baskets = baskets

    # Every route acts on /baskets/{owner_id}: only that user (or an admin) may.

    @requires(scopes=("shopping:read",))
    @get()
    def open_basket(self, request: Request):
        return self._baskets.open_basket(_owner(request))

    @requires(scopes=("shopping:write",))
    @post("/items")
    def add_item(self, request: Request):
        body = request.json("name")
        return self._baskets.add_item(_owner(request), body["name"],
                                      request.int_field("quantity", default=1),
                                      request.float_field("unit_price") if "unit_price" in body else None)

    @requires(scopes=("shopping:write",))
    @delete("/items/{name}")
    def remove_item(self, request: Request):
        return self._baskets.remove_item(_owner(request), request.params["name"])

    @requires(scopes=("shopping:write",))
    @post("/checkout")
    def checkout(self, request: Request):
        return self._baskets.checkout(_owner(request))

    @requires(scopes=("shopping:read",))
    @get("/orders")
    def orders(self, request: Request):
        return self._baskets.orders(_owner(request))


def _owner(request: Request) -> int:
    owner_id = request.int_param("owner_id")
    Principal.of(request).require_owner(owner_id)
    return owner_id
