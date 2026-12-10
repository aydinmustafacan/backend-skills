"""A small dependency-injection container with constructor injection.

Dependencies are declared as type hints on __init__ and resolved by type:

    class TodoService:
        def __init__(self, todos: TodoRepository, shopping_list: ShoppingList): ...

Every binding is a singleton. Binding the same abstraction again replaces the earlier binding, which is how
a composing module (general) swaps a module's default port implementation for an adapter.
"""
import inspect
import typing
from typing import Any, Callable, Generic, TypeVar

T = TypeVar("T")

_UNSET = object()


class DependencyError(Exception):
    pass


class Lazy(Generic[T]):
    """Inject `Lazy[X]` instead of `X` to break a dependency cycle: X is resolved on the first `get()`."""

    def __init__(self, factory: Callable[[], T]):
        self._factory = factory
        self._value: Any = _UNSET

    def get(self) -> T:
        if self._value is _UNSET:
            self._value = self._factory()
        return self._value


class Container:
    def __init__(self):
        self._bindings: dict[type, type] = {}
        self._instances: dict[type, Any] = {}
        self._resolving: list[type] = []
        self._resolved = False

    def bind(self, abstraction: type, implementation: type | None = None) -> "Container":
        """Bind `abstraction` to the class `implementation` (default: itself)."""
        if self._resolved:
            raise DependencyError("bindings are closed once resolution has started")
        self._bindings[abstraction] = implementation or abstraction
        return self

    def instance(self, abstraction: type[T], instance: T) -> "Container":
        """Bind `abstraction` to an object built outside the container (e.g. the DocumentStore)."""
        self._bindings[abstraction] = type(instance)
        self._instances[abstraction] = instance
        return self

    def resolve(self, abstraction: type[T]) -> T:
        self._resolved = True
        if abstraction in self._instances:
            return self._instances[abstraction]
        implementation = self._bindings.get(abstraction)
        if implementation is None:
            raise DependencyError(f"no binding for {abstraction.__qualname__}" + self._chain())
        if abstraction in self._resolving:
            raise DependencyError(f"dependency cycle on {abstraction.__qualname__}{self._chain()}; "
                                  f"inject Lazy[{abstraction.__qualname__}] on one side to break it")
        self._resolving.append(abstraction)
        try:
            instance = self._construct(implementation)
        finally:
            self._resolving.pop()
        self._instances[abstraction] = instance
        return instance

    def resolve_all(self, base: type[T]) -> list[T]:
        """Every bound abstraction that is a subclass of `base`, resolved."""
        return [self.resolve(a) for a in list(self._bindings) if isinstance(a, type) and issubclass(a, base)]

    def _construct(self, cls: type) -> Any:
        hints = typing.get_type_hints(cls.__init__)
        kwargs = {}
        for name, param in inspect.signature(cls.__init__).parameters.items():
            if name == "self" or param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
                continue
            if name in hints:
                kwargs[name] = self._dependency(hints[name])
            elif param.default is param.empty:
                raise DependencyError(f"{cls.__qualname__}.__init__: parameter '{name}' needs a type hint")
        return cls(**kwargs)

    def _dependency(self, hint: Any) -> Any:
        if typing.get_origin(hint) is Lazy:
            (target,) = typing.get_args(hint)
            return Lazy(lambda: self.resolve(target))
        return self.resolve(hint)

    def _chain(self) -> str:
        return f" (while resolving {' -> '.join(t.__qualname__ for t in self._resolving)})" if self._resolving else ""
