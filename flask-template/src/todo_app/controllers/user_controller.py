from __future__ import annotations

from flask import Blueprint
from flask.typing import ResponseReturnValue

from todo_app.controllers.payloads import UserResponse
from todo_app.security.context import SecurityContext
from todo_app.services.user_service import UserService


class UserController(Blueprint):
    def __init__(self, service: UserService, security: SecurityContext) -> None:
        super().__init__("users", __name__, url_prefix="/api/v1/users")
        self._service = service
        self._security = security
        self.add_url_rule("/me", view_func=self.me, methods=["GET"])

    def me(self) -> ResponseReturnValue:
        user = self._service.get(self._security.user_id)
        return UserResponse.model_validate(user).model_dump(mode="json")
