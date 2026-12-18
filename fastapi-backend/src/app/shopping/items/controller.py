from uuid import UUID

from fastapi import Response, status

from app.core.web import Controller, delete, get, post, put
from app.security.guard import AdminPrincipal, public
from app.shopping.items.schemas import CreateItem, ItemResponse, RepriceItem
from app.shopping.items.service import ItemService


class ItemController(Controller):
    prefix = "/shopping/items"
    tags = ("shopping",)

    def __init__(self, items: ItemService) -> None:
        self._items = items

    @public
    @get()
    async def find_all(self) -> list[ItemResponse]:
        return [ItemResponse.model_validate(item) for item in await self._items.find_all()]

    @public
    @get("/{item_id}")
    async def find(self, item_id: UUID) -> ItemResponse:
        return ItemResponse.model_validate(await self._items.get(item_id))

    @post(status_code=status.HTTP_201_CREATED)
    async def create(self, body: CreateItem, _admin: AdminPrincipal) -> ItemResponse:
        return ItemResponse.model_validate(await self._items.create(body))

    @put("/{item_id}")
    async def reprice(self, item_id: UUID, body: RepriceItem, _admin: AdminPrincipal) -> ItemResponse:
        return ItemResponse.model_validate(await self._items.reprice(item_id, body))

    @delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def remove(self, item_id: UUID, _admin: AdminPrincipal) -> Response:
        await self._items.remove(item_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
