"""Deny by default.

Every route needs ``CurrentPrincipal`` (or ``AdminPrincipal``) among its parameters, or ``@public``.
``ensure_secured`` checks this when the app is built, so a route that forgets both stops the boot rather than
being served unprotected.
"""

from collections.abc import Callable, Iterable, Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.routing import BaseRoute

from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.web import container_of
from app.security.access_tokens import AccessTokens
from app.security.principal import ADMIN_ROLE, Principal

_PUBLIC = "__public__"
_bearer = HTTPBearer(auto_error=False)


def authenticate(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    if credentials is None:
        raise UnauthorizedError()
    return container_of(request).resolve(AccessTokens).verify(credentials.credentials)


CurrentPrincipal = Annotated[Principal, Depends(authenticate)]


def require_admin(principal: CurrentPrincipal) -> Principal:
    if ADMIN_ROLE not in principal.roles:
        raise ForbiddenError(f"requires the {ADMIN_ROLE} role")
    return principal


AdminPrincipal = Annotated[Principal, Depends(require_admin)]


def public[F: Callable[..., Any]](endpoint: F) -> F:
    """Mark a route that anyone may call without a token."""
    setattr(endpoint, _PUBLIC, True)
    return endpoint


def ensure_secured(app: FastAPI) -> None:
    for route in _api_routes(app.routes):
        if getattr(route.endpoint, _PUBLIC, False):
            continue
        if not _depends_on(route.dependant, authenticate):
            methods = ",".join(sorted(route.methods or ()))
            raise RuntimeError(
                f"{methods} {route.path} is neither @public nor authenticated: "
                "add a CurrentPrincipal (or AdminPrincipal) parameter, or mark it @public"
            )


def _api_routes(routes: Iterable[BaseRoute]) -> Iterator[APIRoute]:
    """Every APIRoute, also inside included routers (newer FastAPI keeps them nested, not flattened)."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        included = getattr(route, "original_router", None)
        if isinstance(included, APIRouter):
            yield from _api_routes(included.routes)


def _depends_on(dependant: Dependant, call: Callable[..., Any]) -> bool:
    return any(d.call is call or _depends_on(d, call) for d in dependant.dependencies)
