"""The security filter: runs before every request and denies by default."""

from __future__ import annotations

from collections.abc import Collection

from flask import request

from todo_app.domain.errors import InvalidTokenError
from todo_app.security.access_tokens import JwtAccessTokens
from todo_app.security.context import SecurityContext


class AuthenticationFilter:
    """A route is protected unless its endpoint is listed in `public_endpoints`, so a new
    controller can't be left open by forgetting a decorator."""

    def __init__(
        self,
        access_tokens: JwtAccessTokens,
        context: SecurityContext,
        public_endpoints: Collection[str],
    ) -> None:
        self._access_tokens = access_tokens
        self._context = context
        self._public_endpoints = public_endpoints

    def __call__(self) -> None:
        # A routing failure matched no view, so let Flask answer with its 404 or 405.
        if request.routing_exception is not None or request.endpoint in self._public_endpoints:
            return
        self._context.authenticate(self._access_tokens.verify(self._bearer_token()))

    def _bearer_token(self) -> str:
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise InvalidTokenError
        return token
