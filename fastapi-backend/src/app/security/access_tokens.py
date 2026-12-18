"""Short-lived, stateless access tokens: verifying one needs only the signing key, no database call."""

from collections.abc import Iterable

import jwt

from app.core.clock import Clock
from app.core.errors import NotConfiguredError, UnauthorizedError
from app.security.config import SecurityConfig
from app.security.principal import Principal

ALGORITHM = "HS256"
ISSUER = "fastapi-backend"


class AccessTokens:
    def __init__(self, config: SecurityConfig, clock: Clock) -> None:
        self._config = config
        self._clock = clock

    @property
    def ttl_seconds(self) -> int:
        return int(self._config.access_token_ttl.total_seconds())

    def issue(self, user_id: str, roles: Iterable[str]) -> str:
        now = self._clock.now()
        claims = {
            "sub": user_id,
            "roles": sorted(roles),
            "iss": ISSUER,
            "iat": now,
            "exp": now + self._config.access_token_ttl,
        }
        return jwt.encode(claims, self._secret(), algorithm=ALGORITHM)

    def verify(self, token: str) -> Principal:
        try:
            claims = jwt.decode(
                token,
                self._secret(),
                algorithms=[ALGORITHM],
                issuer=ISSUER,
                # Expiry is checked against the injected clock below, so tests can move time.
                options={"require": ["sub", "iss", "iat", "exp"], "verify_exp": False},
            )
        except jwt.InvalidTokenError:
            raise UnauthorizedError("invalid access token") from None
        expires_at = claims["exp"]
        if not isinstance(expires_at, int | float) or expires_at <= self._clock.now().timestamp():
            raise UnauthorizedError("access token expired")
        roles = claims.get("roles", [])
        if not isinstance(claims["sub"], str) or not isinstance(roles, list):
            raise UnauthorizedError("invalid access token")
        return Principal(user_id=claims["sub"], roles=frozenset(str(role) for role in roles))

    def _secret(self) -> str:
        if self._config.jwt_secret is None:
            raise NotConfiguredError("JWT_SECRET")
        return self._config.jwt_secret
