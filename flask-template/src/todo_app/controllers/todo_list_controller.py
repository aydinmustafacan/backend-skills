from __future__ import annotations

from flask import Blueprint, Response, jsonify, request, url_for
from flask.typing import ResponseReturnValue

from todo_app.controllers.payloads import (
    CreateTodoList,
    PageParams,
    TodoListResponse,
    UpdateTodoList,
)
from todo_app.domain.todo_list import TodoList
from todo_app.security.context import SecurityContext
from todo_app.services.todo_list_service import TodoListService


class TodoListController(Blueprint):
    """HTTP routes for lists. Blueprint already defines `get`, `post` and `delete`, so
    handlers use the names index/create/show/edit/destroy to avoid overriding them."""

    def __init__(self, service: TodoListService, security: SecurityContext) -> None:
        super().__init__("todo_lists", __name__, url_prefix="/api/v1/lists")
        self._service = service
        self._security = security
        self.add_url_rule("", view_func=self.index, methods=["GET"])
        self.add_url_rule("", view_func=self.create, methods=["POST"])
        self.add_url_rule("/<list_id>", view_func=self.show, methods=["GET"])
        self.add_url_rule("/<list_id>", view_func=self.edit, methods=["PATCH"])
        self.add_url_rule("/<list_id>", view_func=self.destroy, methods=["DELETE"])

    def index(self) -> ResponseReturnValue:
        page = PageParams.model_validate(request.args.to_dict())
        todo_lists = self._service.list_by_owner(
            self._security.user_id, limit=page.limit, offset=page.offset
        )
        return {
            "data": [_serialize(todo_list) for todo_list in todo_lists],
            "limit": page.limit,
            "offset": page.offset,
        }

    def create(self) -> ResponseReturnValue:
        body = CreateTodoList.model_validate(request.get_json())
        todo_list = self._service.create(self._security.user_id, name=body.name)
        response: Response = jsonify(_serialize(todo_list))
        response.status_code = 201
        response.headers["Location"] = url_for(".show", list_id=todo_list.id)
        return response

    def show(self, list_id: str) -> ResponseReturnValue:
        return _serialize(self._service.get(self._security.user_id, list_id))

    def edit(self, list_id: str) -> ResponseReturnValue:
        body = UpdateTodoList.model_validate(request.get_json())
        changes = body.model_dump(exclude_unset=True)
        return _serialize(self._service.update(self._security.user_id, list_id, **changes))

    def destroy(self, list_id: str) -> ResponseReturnValue:
        self._service.delete(self._security.user_id, list_id)
        return "", 204


def _serialize(todo_list: TodoList) -> dict[str, object]:
    return TodoListResponse.model_validate(todo_list).model_dump(mode="json")
