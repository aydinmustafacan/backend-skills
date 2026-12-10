from core import Controller, Request, created, delete, get, no_content, post, put
from security import public, requires
from shopping.items.services.item_service import ItemService


class ItemController(Controller):
    prefix = "/items"

    def __init__(self, items: ItemService):
        self._items = items

    # Anyone may browse the catalog; only admins change it.

    @public
    @get()
    def list_items(self, request: Request):
        return self._items.list_all()

    @public
    @get("/{id}")
    def find(self, request: Request):
        return self._items.get(request.int_param("id"))

    @requires(scopes=("shopping:write",), roles=("admin",))
    @post()
    def create(self, request: Request):
        body = request.json("name", "unit_price")
        return created(self._items.create(body["name"], request.float_field("unit_price")))

    @requires(scopes=("shopping:write",), roles=("admin",))
    @put("/{id}")
    def reprice(self, request: Request):
        return self._items.reprice(request.int_param("id"), request.float_field("unit_price"))

    @requires(scopes=("shopping:write",), roles=("admin",))
    @delete("/{id}")
    def remove(self, request: Request):
        self._items.remove(request.int_param("id"))
        return no_content()
