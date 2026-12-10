"""JwtRoutePolicy: core's RoutePolicy, bound by this module. Turns the verified claims into a Principal and
enforces @public / @requires before every handler.

Settings (all optional; defaults suit most identity providers):
    security.jwt.user-id-claim   claim holding the numeric user id    (default "sub")
    security.jwt.roles-claim     claim holding roles, dotted for nested (default "roles"; Keycloak:
                                 "realm_access.roles", Cognito: "cognito:groups")
    security.admin-role          role that may act on anyone's resources (default "admin")
Scopes are read from "scope" (space-separated, RFC 8693) or "scp" (a list, Azure AD / Okta).
"""
from typing import Any, Callable

from core import WARMUP, ForbiddenError, RoutePolicy, Settings, UnauthorizedError
from security.principal import Principal

_WARMUP_PRINCIPAL = Principal(subject="warmup", admin=True, internal=True)


class JwtRoutePolicy(RoutePolicy):
    def __init__(self, settings: Settings):
        self._user_id_claim = settings.get("security.jwt.user-id-claim", "sub")
        self._roles_claim = settings.get("security.jwt.roles-claim", "roles")
        self._admin_role = settings.get("security.admin-role", "admin")

    def authenticate(self, raw: Any) -> Principal | None:
        if raw is WARMUP:
            return _WARMUP_PRINCIPAL
        if not isinstance(raw, dict):
            return None
        subject = raw.get("sub")
        if not isinstance(subject, str) or not subject:
            return None  # a token without a subject identifies nobody
        roles = frozenset(_strings(_claim(raw, self._roles_claim)))
        user_id = raw.get(self._user_id_claim)
        return Principal(subject=subject, scopes=frozenset(_scopes(raw)), roles=roles,
                         user_id=_int(user_id), admin=self._admin_role in roles, claims=raw)

    def authorize(self, handler: Callable, principal: Principal | None) -> None:
        if self.is_public(handler) or (principal is not None and principal.internal):
            return
        if principal is None:  # Java already requires a token here; this is the second line of defence
            raise UnauthorizedError("authentication required")
        scopes, roles = getattr(handler, "__requires__", (frozenset(), frozenset()))
        missing = scopes - principal.scopes
        if missing:
            raise ForbiddenError(f"missing scope(s): {', '.join(sorted(missing))}")
        if roles and not roles & principal.roles:
            raise ForbiddenError(f"requires role: {' or '.join(sorted(roles))}")

    def is_public(self, handler: Callable) -> bool:
        return getattr(handler, "__public__", False)


def _claim(claims: dict, path: str) -> Any:
    if path in claims:  # names like "cognito:groups" or ones that contain dots
        return claims[path]
    value: Any = claims
    for part in path.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value


def _scopes(claims: dict) -> list[str]:
    scope = claims.get("scope")
    if isinstance(scope, str):
        return scope.split()
    return _strings(claims.get("scp", scope))


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def _int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdecimal() and len(value) <= 18:
        return int(value)
    return None
