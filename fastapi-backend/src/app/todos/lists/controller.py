from uuid import UUID

from fastapi import status

from app.core.web import Controller, get, post, put
from app.security.guard import CurrentPrincipal
from app.todos.lists.schemas import CreateTodoList, TodoListResponse, UpdateTodoList
from app.todos.lists.service import TodoListService


class TodoListController(Controller):
    prefix = "/todos/lists"
    tags = ("todos",)

    def __init__(self, lists: TodoListService) -> None:
        self._lists = lists

    @get()
    async def find_all(self, principal: CurrentPrincipal) -> list[TodoListResponse]:
        lists = await self._lists.find_all(principal.user_id)
        return [TodoListResponse.model_validate(todo_list) for todo_list in lists]

    @post(status_code=status.HTTP_201_CREATED)
    async def create(self, body: CreateTodoList, principal: CurrentPrincipal) -> TodoListResponse:
        return TodoListResponse.model_validate(await self._lists.create(principal.user_id, body))

    @get("/{list_id}")
    async def find(self, list_id: UUID, principal: CurrentPrincipal) -> TodoListResponse:
        return TodoListResponse.model_validate(await self._lists.get(principal.user_id, list_id))

    @put("/{list_id}")
    async def update(
        self, list_id: UUID, body: UpdateTodoList, principal: CurrentPrincipal
    ) -> TodoListResponse:
        todo_list = await self._lists.update(principal.user_id, list_id, body)
        return TodoListResponse.model_validate(todo_list)
