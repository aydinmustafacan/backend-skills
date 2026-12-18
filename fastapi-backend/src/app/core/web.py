"""Class-based controllers on top of FastAPI.

A controller is a container component: its services arrive through ``__init__``, and its routes are methods
marked with ``@get``, ``@post``, ``@put`` or ``@delete``:

    class TodoListController(Controller):
        prefix = "/todos/lists"

        def __init__(self, lists: TodoListService) -> None:
            self._lists = lists

        @get("/{list_id}")
        async def find(self, list_id: UUID, principal: CurrentPrincipal) -> TodoListResponse: ...

Everything else about a route (path and query parameters, bodies, ``Depends``) is plain FastAPI.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ClassVar

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse, Response

from app.core.di import Container
from app.core.errors import AppError, UnauthorizedError

_ROUTES = "__routes__"


@dataclass(frozen=True)
class _Route:
    method: str
    path: str
    options: dict[str, Any]


def _route[F: Callable[..., Any]](method: str, path: str, options: dict[str, Any]) -> Callable[[F], F]:
    def decorate(function: F) -> F:
        routes: list[_Route] = getattr(function, _ROUTES, [])
        setattr(function, _ROUTES, [*routes, _Route(method, path, options)])
        return function

    return decorate


def get[F: Callable[..., Any]](path: str = "", **options: Any) -> Callable[[F], F]:
    return _route("GET", path, options)


def post[F: Callable[..., Any]](path: str = "", **options: Any) -> Callable[[F], F]:
    return _route("POST", path, options)


def put[F: Callable[..., Any]](path: str = "", **options: Any) -> Callable[[F], F]:
    return _route("PUT", path, options)


def delete[F: Callable[..., Any]](path: str = "", **options: Any) -> Callable[[F], F]:
    return _route("DELETE", path, options)


class Controller:
    prefix: ClassVar[str] = ""
    tags: ClassVar[tuple[str, ...]] = ()

    def router(self) -> APIRouter:
        """An APIRouter whose endpoints are this instance's route methods, in definition order."""
        router = APIRouter(prefix=self.prefix, tags=list(self.tags))
        for name, attribute in vars(type(self)).items():
            for route in getattr(attribute, _ROUTES, ()):
                router.add_api_route(route.path, getattr(self, name), methods=[route.method], **route.options)
        return router


def container_of(request: Request) -> Container:
    container: Container = request.app.state.container
    return container


def install_error_handlers(app: FastAPI) -> None:
    async def handle_app_error(_request: Request, error: Exception) -> Response:
        assert isinstance(error, AppError)
        headers = {"WWW-Authenticate": "Bearer"} if isinstance(error, UnauthorizedError) else None
        return JSONResponse({"detail": error.message}, status_code=error.status_code, headers=headers)

    app.add_exception_handler(AppError, handle_app_error)
