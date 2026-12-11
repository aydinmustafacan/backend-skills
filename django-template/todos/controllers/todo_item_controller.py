from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from core.http.controller import Controller
from todos.serializers import CreateTodoItemRequest, TodoItemResponse, UpdateTodoItemRequest
from todos.services.todo_item_service import TodoItemService


@extend_schema(tags=["items"])
class TodoItemController(Controller):
    todo_item_service: TodoItemService = None  # as_view() placeholder, see Controller.

    def __init__(self, *, todo_item_service: TodoItemService, **kwargs) -> None:
        super().__init__(**kwargs)
        self._items = todo_item_service

    @extend_schema(responses={200: TodoItemResponse(many=True)})
    def list(self, request: Request, list_id: UUID) -> Response:
        items = self._items.list_for_list(request.user.id, list_id)
        return Response(TodoItemResponse(items, many=True).data)

    @extend_schema(request=CreateTodoItemRequest, responses={201: TodoItemResponse})
    def create(self, request: Request, list_id: UUID) -> Response:
        body = self.validated(CreateTodoItemRequest, request.data)
        item = self._items.create(request.user.id, list_id, body["title"])
        return Response(TodoItemResponse(item).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: TodoItemResponse})
    def retrieve(self, request: Request, list_id: UUID, item_id: UUID) -> Response:
        item = self._items.get(request.user.id, list_id, item_id)
        return Response(TodoItemResponse(item).data)

    @extend_schema(request=UpdateTodoItemRequest, responses={200: TodoItemResponse})
    def partial_update(self, request: Request, list_id: UUID, item_id: UUID) -> Response:
        body = self.validated(UpdateTodoItemRequest, request.data)
        item = self._items.update(request.user.id, list_id, item_id, **body)
        return Response(TodoItemResponse(item).data)

    @extend_schema(responses={204: None})
    def destroy(self, request: Request, list_id: UUID, item_id: UUID) -> Response:
        self._items.delete(request.user.id, list_id, item_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
