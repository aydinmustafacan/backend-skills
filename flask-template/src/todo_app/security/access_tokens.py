"""Short-lived, stateless access tokens.

Verifying one needs only the signing key, so authenticating a request costs no database
call and any number of app instances can do it independently.
"""

from __future__ import annotations

from datetime import timedelta

import jwt

from todo_app.domain.entity import utc_now
from todo_app.domain.errors import InvalidTokenError

ALGORITHM = "HS256"
ISSUER = "todo-app"


class JwtAccessTokens:
    def __init__(self, *, secret: str, ttl: timedelta) -> None:
        self._secret = secret
        self._ttl = ttl

    @property
    def ttl_seconds(self) -> int:
        return int(self._ttl.total_seconds())

    def issue(self, user_id: str) -> str:
        now = utc_now()
        claims = {"sub": user_id, "iss": ISSUER, "iat": now, "exp": now + self._ttl}
        return jwt.encode(claims, self._secret, algorithm=ALGORITHM)

    def verify(self, token: str) -> str:
        """Return the user id, or raise InvalidTokenError."""
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=[ALGORITHM],
                issuer=ISSUER,
                options={"require": ["sub", "iss", "iat", "exp"]},
            )
        except jwt.InvalidTokenError as error:
            raise InvalidTokenError from error
        user_id: str = claims["sub"]
        return user_id
