from __future__ import annotations

from flask import Blueprint, Response, jsonify, request, url_for
from flask.typing import ResponseReturnValue

from todo_app.controllers.payloads import (
    Login,
    RefreshTokenBody,
    Register,
    TokenPairResponse,
    UserResponse,
)
from todo_app.services.token_service import TokenPair, TokenService
from todo_app.services.user_service import UserService


class AuthController(Blueprint):
    """Public routes for accounts and sessions. `sign_up` isn't called `register` because
    that would override Blueprint.register."""

    def __init__(self, users: UserService, tokens: TokenService) -> None:
        super().__init__("auth", __name__, url_prefix="/api/v1/auth")
        self._users = users
        self._tokens = tokens
        self.add_url_rule("/register", view_func=self.sign_up, methods=["POST"])
        self.add_url_rule("/login", view_func=self.login, methods=["POST"])
        self.add_url_rule("/refresh", view_func=self.refresh, methods=["POST"])
        self.add_url_rule("/logout", view_func=self.logout, methods=["POST"])

    def sign_up(self) -> ResponseReturnValue:
        body = Register.model_validate(request.get_json())
        user = self._users.register(email=body.email, password=body.password.get_secret_value())
        response: Response = jsonify(UserResponse.model_validate(user).model_dump(mode="json"))
        response.status_code = 201
        response.headers["Location"] = url_for("users.me")
        return response

    def login(self) -> ResponseReturnValue:
        body = Login.model_validate(request.get_json())
        user = self._users.authenticate(email=body.email, password=body.password.get_secret_value())
        return _token_response(self._tokens.issue(user.id))

    def refresh(self) -> ResponseReturnValue:
        body = RefreshTokenBody.model_validate(request.get_json())
        return _token_response(self._tokens.refresh(body.refresh_token.get_secret_value()))

    def logout(self) -> ResponseReturnValue:
        body = RefreshTokenBody.model_validate(request.get_json())
        self._tokens.revoke(body.refresh_token.get_secret_value())
        return "", 204


def _token_response(pair: TokenPair) -> Response:
    response: Response = jsonify(TokenPairResponse.model_validate(pair).model_dump(mode="json"))
    response.headers["Cache-Control"] = "no-store"
    return response
