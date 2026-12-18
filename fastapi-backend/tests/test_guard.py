import pytest

from app.core.di import Container
from app.core.module import CoreModule, Module
from app.core.web import Controller, get
from app.main import create_app
from app.security.module import SecurityModule
from tests.conftest import ENVIRONMENT


class ForgetfulController(Controller):
    prefix = "/forgetful"

    @get()
    async def find_all(self) -> list[str]:
        return []


class ForgetfulModule(Module):
    controllers = (ForgetfulController,)

    def configure(self, container: Container) -> None:
        container.bind(ForgetfulController)


def test_a_route_that_is_neither_public_nor_authenticated_stops_the_boot() -> None:
    with pytest.raises(RuntimeError, match="GET /forgetful is neither @public nor authenticated"):
        create_app(ENVIRONMENT, modules=(CoreModule(), SecurityModule(), ForgetfulModule()))
