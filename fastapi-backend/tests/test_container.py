from abc import ABC, abstractmethod

import pytest

from app.core.di import Container, DependencyError, Lazy


class Greeter(ABC):
    @abstractmethod
    def greet(self) -> str: ...


class English(Greeter):
    def greet(self) -> str:
        return "hello"


class Turkish(Greeter):
    def greet(self) -> str:
        return "merhaba"


class Service:
    def __init__(self, greeter: Greeter) -> None:
        self.greeter = greeter


def test_constructor_dependencies_are_resolved_by_type_as_singletons() -> None:
    container = Container().bind(Greeter, English).bind(Service)

    service = container.resolve(Service)

    assert service.greeter.greet() == "hello"
    assert container.resolve(Service) is service


def test_a_later_binding_replaces_an_earlier_one() -> None:
    container = Container().bind(Greeter, English).bind(Service).bind(Greeter, Turkish)

    assert container.resolve(Service).greeter.greet() == "merhaba"


def test_a_missing_binding_names_the_chain() -> None:
    container = Container().bind(Service)

    with pytest.raises(DependencyError, match=r"no binding for Greeter \(while resolving Service\)"):
        container.resolve(Service)


class Chicken:
    def __init__(self, egg: "Egg") -> None:
        self.egg = egg


class Egg:
    def __init__(self, chicken: Chicken) -> None:
        self.chicken = chicken


class LazyEgg:
    def __init__(self, chicken: Lazy["LazyChicken"]) -> None:
        self.chicken = chicken


class LazyChicken:
    def __init__(self, egg: LazyEgg) -> None:
        self.egg = egg


def test_a_cycle_is_reported() -> None:
    container = Container().bind(Chicken).bind(Egg)

    with pytest.raises(DependencyError, match="dependency cycle on Chicken"):
        container.resolve(Chicken)


def test_lazy_breaks_a_cycle() -> None:
    container = Container().bind(LazyChicken).bind(LazyEgg)

    chicken = container.resolve(LazyChicken)

    assert chicken.egg.chicken.get() is chicken


def test_bindings_are_closed_once_resolution_starts() -> None:
    container = Container().bind(Greeter, English)
    container.resolve(Greeter)

    with pytest.raises(DependencyError):
        container.bind(Greeter, Turkish)
