"""A small dependency-injection container with constructor injection.

Dependencies are declared as type hints on ``__init__`` and resolved by type, as in Spring:

    class BasketService:
        def __init__(self, repository: BasketRepository, checkout_listener: CheckoutListener) -> None: ...

Every binding is a singleton. Binding the same abstraction again replaces the earlier binding: that is how
``general`` swaps a feature module's no-op port for an adapter, and how tests swap the clock.
"""

import inspect
import typing
from collections.abc import Callable
from typing import Any, cast


class DependencyError(Exception):
    """A binding is missing, a constructor parameter has no type hint, or the graph has a cycle."""


class Lazy[T]:
    """Inject ``Lazy[X]`` instead of ``X`` to break a dependency cycle: X is resolved on the first
    ``get()``."""

    def __init__(self, factory: Callable[[], T]) -> None:
        self._factory = factory
        self._resolved = False
        self._value: T | None = None

    def get(self) -> T:
        if not self._resolved:
            self._value = self._factory()
            self._resolved = True
        return cast(T, self._value)


class Container:
    def __init__(self) -> None:
        self._bindings: dict[type[Any], type[Any]] = {}
        self._instances: dict[type[Any], Any] = {}
        self._resolving: list[type[Any]] = []
        self._closed = False

    def bind[T](self, abstraction: type[T], implementation: type[T] | None = None) -> "Container":
        """Bind ``abstraction`` to the class ``implementation`` (by default: itself)."""
        self._check_open()
        self._bindings[abstraction] = implementation or abstraction
        self._instances.pop(abstraction, None)
        return self

    def instance[T](self, abstraction: type[T], value: T) -> "Container":
        """Bind ``abstraction`` to an object built outside the container."""
        self._check_open()
        self._bindings[abstraction] = type(value)
        self._instances[abstraction] = value
        return self

    def is_bound(self, abstraction: type[Any]) -> bool:
        return abstraction in self._bindings

    def resolve[T](self, abstraction: type[T]) -> T:
        self._closed = True
        if abstraction in self._instances:
            return cast(T, self._instances[abstraction])
        implementation = self._bindings.get(abstraction)
        if implementation is None:
            raise DependencyError(f"no binding for {abstraction.__qualname__}{self._chain()}")
        if abstraction in self._resolving:
            raise DependencyError(
                f"dependency cycle on {abstraction.__qualname__}{self._chain()}; "
                f"inject Lazy[{abstraction.__qualname__}] on one side to break it"
            )
        self._resolving.append(abstraction)
        try:
            value = self._construct(implementation)
        finally:
            self._resolving.pop()
        self._instances[abstraction] = value
        return cast(T, value)

    def _construct(self, cls: type[Any]) -> Any:
        if cls.__init__ is object.__init__:
            return cls()
        hints = typing.get_type_hints(cls.__init__)
        arguments: dict[str, Any] = {}
        for name, parameter in inspect.signature(cls.__init__).parameters.items():
            if name == "self" or parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
                continue
            if name in hints:
                arguments[name] = self._dependency(hints[name])
            elif parameter.default is parameter.empty:
                raise DependencyError(f"{cls.__qualname__}.__init__: parameter '{name}' needs a type hint")
        return cls(**arguments)

    def _dependency(self, hint: Any) -> Any:
        if typing.get_origin(hint) is Lazy:
            (target,) = typing.get_args(hint)
            return Lazy(lambda: self.resolve(target))
        return self.resolve(hint)

    def _check_open(self) -> None:
        if self._closed:
            raise DependencyError("bindings are closed once resolution has started")

    def _chain(self) -> str:
        if not self._resolving:
            return ""
        return f" (while resolving {' -> '.join(t.__qualname__ for t in self._resolving)})"
