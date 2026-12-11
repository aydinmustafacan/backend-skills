from __future__ import annotations

from flask import Blueprint, Response, jsonify, request, url_for
from flask.typing import ResponseReturnValue

from todo_app.controllers.payloads import (
    CreateTodoItem,
    PageParams,
    TodoItemResponse,
    UpdateTodoItem,
)
from todo_app.domain.todo_item import TodoItem
from todo_app.security.context import SecurityContext
from todo_app.services.todo_item_service import TodoItemService


class TodoItemController(Blueprint):
    """HTTP routes for the items in a list. See TodoListController for the handler names."""

    def __init__(self, service: TodoItemService, security: SecurityContext) -> None:
        super().__init__("todo_items", __name__, url_prefix="/api/v1/lists/<list_id>/items")
        self._service = service
        self._security = security
        self.add_url_rule("", view_func=self.index, methods=["GET"])
        self.add_url_rule("", view_func=self.create, methods=["POST"])
        self.add_url_rule("/<item_id>", view_func=self.show, methods=["GET"])
        self.add_url_rule("/<item_id>", view_func=self.edit, methods=["PATCH"])
        self.add_url_rule("/<item_id>", view_func=self.destroy, methods=["DELETE"])

    def index(self, list_id: str) -> ResponseReturnValue:
        page = PageParams.model_validate(request.args.to_dict())
        items = self._service.list_by_todo_list(
            self._security.user_id, list_id, limit=page.limit, offset=page.offset
        )
        return {
            "data": [_serialize(item) for item in items],
            "limit": page.limit,
            "offset": page.offset,
        }

    def create(self, list_id: str) -> ResponseReturnValue:
        body = CreateTodoItem.model_validate(request.get_json())
        item = self._service.create(
            self._security.user_id, list_id, title=body.title, description=body.description
        )
        response: Response = jsonify(_serialize(item))
        response.status_code = 201
        response.headers["Location"] = url_for(".show", list_id=list_id, item_id=item.id)
        return response

    def show(self, list_id: str, item_id: str) -> ResponseReturnValue:
        return _serialize(self._service.get(self._security.user_id, list_id, item_id))

    def edit(self, list_id: str, item_id: str) -> ResponseReturnValue:
        body = UpdateTodoItem.model_validate(request.get_json())
        changes = body.model_dump(exclude_unset=True)
        return _serialize(self._service.update(self._security.user_id, list_id, item_id, **changes))

    def destroy(self, list_id: str, item_id: str) -> ResponseReturnValue:
        self._service.delete(self._security.user_id, list_id, item_id)
        return "", 204


def _serialize(item: TodoItem) -> dict[str, object]:
    return TodoItemResponse.model_validate(item).model_dump(mode="json")
