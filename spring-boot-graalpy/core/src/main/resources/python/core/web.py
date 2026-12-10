"""Controllers, route decorators and the router that dispatches requests forwarded from Java.

    class TodoController(Controller):
        prefix = "/todos"

        def __init__(self, todos: TodoService): ...

        @get("/{id}")
        def find(self, request: Request): return self._todos.get(request.int_param("id"))

A handler returns a value (serialised to JSON, status 200), or a Response for another status.
Domain errors raised by services become 400/404/409.
"""
import dataclasses
import inspect
import json
import re
import sys
import traceback
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import parse_qsl

from core.errors import (ConflictError, DomainError, ForbiddenError, NotConfiguredError, NotFoundError,
                         UnauthorizedError, ValidationError)

ERROR_STATUS: dict[type[DomainError], int] = {ValidationError: 400, UnauthorizedError: 401, ForbiddenError: 403,
                                              NotFoundError: 404, ConflictError: 409, NotConfiguredError: 503}

# The principal of warm-up requests. Only Python can create it (Java passes JSON), and only the throwaway warm-up
# app uses it, so no real request can ever carry it.
WARMUP = object()


def route(method: str, path: str):
    def decorate(handler):
        handler.__route__ = (method, path)
        return handler
    return decorate


def get(path: str = ""): return route("GET", path)
def post(path: str = ""): return route("POST", path)
def put(path: str = ""): return route("PUT", path)
def delete(path: str = ""): return route("DELETE", path)


class Controller:
    """Base class for controllers. `prefix` is prepended to the path of every route in the class."""
    prefix: str = ""


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    params: dict[str, str]   # from the path template, e.g. {id}
    query: dict[str, str]
    body: Any                # parsed JSON, or None
    principal: Any = None    # who is calling, as the RoutePolicy authenticated it (security.Principal), or None

    def int_param(self, name: str) -> int:
        return _to_int(name, self.params[name])

    def int_query(self, name: str) -> int | None:
        return None if name not in self.query else _to_int(name, self.query[name])

    def json(self, *required: str) -> dict:
        if not isinstance(self.body, dict):
            raise ValidationError("request body must be a JSON object")
        missing = [f for f in required if f not in self.body]
        if missing:
            raise ValidationError(f"missing field(s): {', '.join(missing)}")
        return self.body

    def int_field(self, name: str, default: int | None = None) -> int:
        return self._field(name, default, int)

    def float_field(self, name: str, default: float | None = None) -> float:
        return self._field(name, default, float)

    def _field(self, name, default, kind):
        body = self.json() if default is None else (self.body if isinstance(self.body, dict) else {})
        value = body.get(name, default)
        if value is None:
            raise ValidationError(f"missing field: {name}")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or (kind is int and value != int(value)):
            raise ValidationError(f"'{name}' must be {'an integer' if kind is int else 'a number'}")
        return kind(value)


@dataclass(frozen=True)
class Response:
    body: Any = None
    status: int = 200


def created(body: Any) -> Response: return Response(body, 201)
def no_content() -> Response: return Response(None, 204)


class RoutePolicy:
    """Decides who may call a route. Runs before every handler. The default lets everyone in; the security
    module rebinds it (`container.bind(RoutePolicy, JwtRoutePolicy)`) to authenticate and authorize."""

    def authenticate(self, raw: Any) -> Any:
        """Turn what Java passed (verified token claims as a dict, None, or WARMUP) into a principal."""
        return raw

    def authorize(self, handler: Callable, principal: Any) -> None:
        """Raise UnauthorizedError / ForbiddenError to refuse the call."""

    def is_public(self, handler: Callable) -> bool:
        """Whether the route needs no identity (Java lets anonymous callers through to it)."""
        return True


class Router:
    def __init__(self, policy: RoutePolicy | None = None):
        self._policy = policy or RoutePolicy()
        self._routes: list[tuple[str, str, re.Pattern, Callable[[Request], Any]]] = []

    def register(self, controller: Controller) -> None:
        for name, function in inspect.getmembers(type(controller), inspect.isfunction):
            spec = getattr(function, "__route__", None)
            if spec:
                method, path = spec
                template = (controller.prefix + path).rstrip("/") or "/"
                pattern = re.compile(re.sub(r"\{(\w+)}", r"(?P<\1>[^/]+)", template))
                self._routes.append((method, template, pattern, getattr(controller, name)))

    def public_routes(self) -> list[tuple[str, str]]:
        """(method, path template) of every route the policy declares public."""
        return [(m, t) for m, t, _, handler in self._routes if self._policy.is_public(handler)]

    def dispatch(self, method: str, path: str, query: str | None, body: str | None,
                 principal: Any = None) -> tuple[int, str]:
        path = path.rstrip("/") or "/"
        path_matched = False
        for route_method, _, pattern, handler in self._routes:
            match = pattern.fullmatch(path)
            if not match:
                continue
            path_matched = True
            if route_method == method:
                return self._invoke(handler, lambda: self._request(
                    handler, method, path, match.groupdict(), query, body, principal))
        return (405, _error("method not allowed")) if path_matched else (404, _error(f"no route for {path}"))

    def _request(self, handler, method, path, params, query, body, raw_principal) -> Request:
        principal = self._policy.authenticate(raw_principal)
        self._policy.authorize(handler, principal)  # before the body is even parsed
        return Request(method, path, params, dict(parse_qsl(query or "")), parse_body(body), principal)

    @staticmethod
    def _invoke(handler, request: Callable[[], Request]) -> tuple[int, str]:
        try:
            result = handler(request())
        except DomainError as e:
            status = next((ERROR_STATUS[t] for t in type(e).__mro__ if t in ERROR_STATUS), 400)
            return status, _error(e.message)
        except Exception as e:
            traceback.print_exc(file=sys.stderr)
            return 500, _error(f"{type(e).__name__}: {e}")
        response = result if isinstance(result, Response) else Response(result)
        return response.status, "" if response.body is None else json.dumps(response.body, default=_to_json)


def parse_body(body: str | None) -> Any:
    if not body:
        return None
    try:
        return json.loads(body)
    except json.JSONDecodeError as e:
        raise ValidationError(f"invalid JSON: {e.msg}") from None


def _to_json(value: Any) -> Any:
    if dataclasses.is_dataclass(value):
        return dataclasses.asdict(value)
    raise TypeError(f"{type(value).__name__} is not JSON serialisable")


def _to_int(name: str, raw: str) -> int:
    try:
        return int(raw)
    except ValueError:
        raise ValidationError(f"'{name}' must be an integer") from None


def _error(message: str) -> str:
    return json.dumps({"error": message})
