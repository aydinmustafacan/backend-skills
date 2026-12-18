from app.core.clock import Clock, SystemClock
from app.core.di import Container
from app.core.web import Controller


class Module:
    """A feature module: binds its components and lists its controllers.

    ``app.main`` configures modules in order, so a later module (``general``) can rebind what an earlier one
    bound. Every controller is resolved before the server starts, so a missing binding or a cycle stops the
    boot instead of failing a request.
    """

    controllers: tuple[type[Controller], ...] = ()

    def configure(self, container: Container) -> None:
        pass

    async def startup(self, container: Container) -> None:
        """Runs once when the server starts, after every module is configured."""


class CoreModule(Module):
    def configure(self, container: Container) -> None:
        container.bind(Clock, SystemClock)
