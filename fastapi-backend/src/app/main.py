"""Composition root: the only place that knows every module.

uv run uvicorn app.main:create_app --factory --reload
"""

from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.database import Database
from app.core.di import Container
from app.core.module import CoreModule, Module
from app.core.settings import Environment
from app.core.web import install_error_handlers
from app.general.module import GeneralModule
from app.security.guard import ensure_secured, public
from app.security.module import SecurityModule
from app.shopping.module import ShoppingModule
from app.todos.module import TodosModule

# Configured in this order: a later module may rebind what an earlier one bound, so general comes last.
MODULES: tuple[Module, ...] = (
    CoreModule(),
    SecurityModule(),
    TodosModule(),
    ShoppingModule(),
    GeneralModule(),
)


@public
async def health() -> dict[str, str]:
    return {"status": "ok"}


def create_app(
    environment: Mapping[str, str] | None = None,
    *,
    modules: Sequence[Module] = MODULES,
    overrides: Callable[[Container], None] | None = None,
) -> FastAPI:
    """Builds the app. ``environment`` defaults to ``os.environ``; ``overrides`` rebinds components after
    every module, as tests do with the clock. With ``DATABASE_URL`` the repositories use PostgreSQL (run
    ``alembic upgrade head`` first), without it they keep data in memory."""
    settings = Environment(environment)
    container = Container()
    container.instance(Environment, settings)
    # Before the modules: each one binds its SQL repositories when a Database is bound, else in-memory ones.
    database = Database.from_environment(settings)
    if database is not None:
        container.instance(Database, database)
    for module in modules:
        module.configure(container)
    if overrides is not None:
        overrides(container)
    # Resolve the whole graph now: a missing binding, a cycle or an invalid setting stops the boot.
    controllers = [container.resolve(c) for module in modules for c in module.controllers]

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        for module in modules:
            await module.startup(container)
        yield
        if database is not None:
            await database.dispose()

    app = FastAPI(title="FastAPI backend", lifespan=lifespan)
    app.state.container = container
    install_error_handlers(app)
    app.add_api_route("/health", health, methods=["GET"], tags=["health"])
    for controller in controllers:
        app.include_router(controller.router(), prefix="/api")
    ensure_secured(app)
    return app
