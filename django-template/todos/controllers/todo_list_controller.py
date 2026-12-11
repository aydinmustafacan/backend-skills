from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from core.http.controller import Controller
from todos.serializers import TodoListRequest, TodoListResponse
from todos.services.todo_list_service import TodoListService


@extend_schema(tags=["lists"])
class TodoListController(Controller):
    todo_list_service: TodoListService = None  # as_view() placeholder, see Controller.

    def __init__(self, *, todo_list_service: TodoListService, **kwargs) -> None:
        super().__init__(**kwargs)
        self._lists = todo_list_service

    @extend_schema(responses={200: TodoListResponse(many=True)})
    def list(self, request: Request) -> Response:
        todo_lists = self._lists.list_for_owner(request.user.id)
        return Response(TodoListResponse(todo_lists, many=True).data)

    @extend_schema(request=TodoListRequest, responses={201: TodoListResponse})
    def create(self, request: Request) -> Response:
        body = self.validated(TodoListRequest, request.data)
        todo_list = self._lists.create(request.user.id, body["title"])
        return Response(TodoListResponse(todo_list).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: TodoListResponse})
    def retrieve(self, request: Request, list_id: UUID) -> Response:
        todo_list = self._lists.get_for_owner(request.user.id, list_id)
        return Response(TodoListResponse(todo_list).data)

    @extend_schema(request=TodoListRequest, responses={200: TodoListResponse})
    def partial_update(self, request: Request, list_id: UUID) -> Response:
        body = self.validated(TodoListRequest, request.data)
        todo_list = self._lists.rename(request.user.id, list_id, body["title"])
        return Response(TodoListResponse(todo_list).data)

    @extend_schema(responses={204: None})
    def destroy(self, request: Request, list_id: UUID) -> Response:
        self._lists.delete(request.user.id, list_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
