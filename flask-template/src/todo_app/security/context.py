"""Who is making the current request. The counterpart of Spring's SecurityContextHolder."""

from __future__ import annotations

from flask import g

from todo_app.domain.errors import InvalidTokenError


class SecurityContext:
    """Injected into controllers, so `flask.g` stays an implementation detail of this class."""

    def authenticate(self, user_id: str) -> None:
        g.authenticated_user_id = user_id

    @property
    def user_id(self) -> str:
        """The authenticated user. Fails closed if a route somehow skipped the filter."""
        user_id: str | None = g.get("authenticated_user_id")
        if user_id is None:
            raise InvalidTokenError
        return user_id
