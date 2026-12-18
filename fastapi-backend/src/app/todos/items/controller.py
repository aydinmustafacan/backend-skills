from uuid import UUID

from fastapi import Response, status

from app.core.web import Controller, delete, get, post, put
from app.security.guard import CurrentPrincipal
from app.todos.items.schemas import CreateTodoItem, TodoItemResponse, UpdateTodoItem
from app.todos.items.service import TodoItemService


class TodoItemController(Controller):
    prefix = "/todos/lists/{list_id}/items"
    tags = ("todos",)

    def __init__(self, items: TodoItemService) -> None:
        self._items = items

    @get()
    async def find_all(self, list_id: UUID, principal: CurrentPrincipal) -> list[TodoItemResponse]:
        items = await self._items.find_all(principal.user_id, list_id)
        return [TodoItemResponse.model_validate(item) for item in items]

    @post(status_code=status.HTTP_201_CREATED)
    async def create(
        self, list_id: UUID, body: CreateTodoItem, principal: CurrentPrincipal
    ) -> TodoItemResponse:
        item = await self._items.create(principal.user_id, list_id, body)
        return TodoItemResponse.model_validate(item)

    @get("/{item_id}")
    async def find(self, list_id: UUID, item_id: UUID, principal: CurrentPrincipal) -> TodoItemResponse:
        item = await self._items.get(principal.user_id, list_id, item_id)
        return TodoItemResponse.model_validate(item)

    @put("/{item_id}")
    async def update(
        self, list_id: UUID, item_id: UUID, body: UpdateTodoItem, principal: CurrentPrincipal
    ) -> TodoItemResponse:
        item = await self._items.update(principal.user_id, list_id, item_id, body)
        return TodoItemResponse.model_validate(item)

    @delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def remove(self, list_id: UUID, item_id: UUID, principal: CurrentPrincipal) -> Response:
        await self._items.delete(principal.user_id, list_id, item_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
