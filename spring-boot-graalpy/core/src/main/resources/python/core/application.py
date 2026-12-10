"""Composition root: builds one DI container and one router from the Python modules on the classpath.

Every module package has a `module.py` describing itself:

    DEPENDS = ("core",)                    # modules that must be configured first
    def configure(container): ...          # bindings
    CONTROLLERS = (TodoController,)        # resolved from the container, routes registered
    WARMUP = (("GET", "/todos", None),)    # sample requests replayed at boot (method, path, body)
    INDEXES = (("todos", {"owner_id": 1}, {}),)  # (collection, keys, {"unique", "partial"}) created at boot
"""
import importlib
import json
from types import ModuleType

from core.di import Container
from core.host import from_host
from core.settings import Settings
from core.store import DocumentStore
from core.web import WARMUP, RoutePolicy, Router


class Application:
    def __init__(self, container: Container, router: Router, modules: list[ModuleType], warmup: bool = False):
        self._container = container
        self._router = router
        self._modules = modules
        self._warmup = warmup

    @classmethod
    def from_modules(cls, names: list[str], store: DocumentStore, settings: Settings | None = None,
                     warmup: bool = False) -> "Application":
        """`warmup`: a throwaway app whose requests all run as the WARMUP principal (see core.web)."""
        modules = _dependency_order({name: importlib.import_module(f"{name}.module") for name in names})
        for module in modules:
            for collection, keys, options in getattr(module, "INDEXES", ()):
                store.ensure_index(collection, keys, **options)
        container = Container().instance(DocumentStore, store).instance(Settings, settings or Settings(None))
        container.bind(RoutePolicy)  # default: open; the security module rebinds it
        for module in modules:  # dependencies first, so a composing module can override their bindings
            module.configure(container)
        router = Router(container.resolve(RoutePolicy))
        for module in modules:
            for controller in getattr(module, "CONTROLLERS", ()):
                router.register(container.resolve(controller))
        return cls(container, router, modules, warmup)

    def handle(self, method, path, query, body, principal=None) -> tuple[int, str]:
        """`principal`: the verified JWT claims as JSON (Java checked the signature), or None if anonymous."""
        query, body, principal = from_host(query), from_host(body), from_host(principal)
        claims = WARMUP if self._warmup else (None if principal is None else json.loads(str(principal)))
        return self._router.dispatch(str(method), str(path),
                                     None if query is None else str(query),
                                     None if body is None else str(body), claims)

    def public_routes(self) -> list[list[str]]:
        return [[method, path] for method, path in self._router.public_routes()]

    def warmup_requests(self) -> list[list]:
        return [[method, path, None if body is None else json.dumps(body)]
                for module in self._modules for method, path, body in getattr(module, "WARMUP", ())]


def _dependency_order(modules: dict[str, ModuleType]) -> list[ModuleType]:
    ordered: list[str] = []
    visiting: set[str] = set()

    def visit(name: str, needed_by: str | None) -> None:
        if name in ordered:
            return
        if name not in modules:
            raise ImportError(f"module '{needed_by}' depends on '{name}', which is not on the classpath")
        if name in visiting:
            raise ImportError(f"module dependency cycle through '{name}'")
        visiting.add(name)
        for dependency in getattr(modules[name], "DEPENDS", ()):
            visit(dependency, name)
        visiting.discard(name)
        ordered.append(name)

    for name in sorted(modules):
        visit(name, None)
    return [modules[name] for name in ordered]
