"""Enforces the dependency rule, so the layering can't quietly erode.

Inner layers must not import frameworks or concrete repositories. A violation
fails the build instead of waiting for someone to notice it in review.
"""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FEATURES = ("users", "todos")

FRAMEWORKS = ("django", "rest_framework", "drf_spectacular")
CONCRETE_STORES = ("repositories.django_", "repositories.in_memory_")
ORM_MODELS = ("users.models", "todos.models", "todos.entities")


def imports_in(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def files(*patterns: str) -> list[Path]:
    found = [p for f in FEATURES for pattern in patterns for p in (ROOT / f).glob(pattern)]
    return [p for p in found if p.name != "__init__.py"]


def violations(path: Path, forbidden: tuple[str, ...]) -> list[str]:
    return [
        name
        for name in imports_in(path)
        if any(name == bad or name.startswith(f"{bad}.") or f".{bad}" in name for bad in forbidden)
    ]


INNER_LAYERS = files(
    "domain.py",
    "services/*.py",
    "repositories/todo_item_repository.py",
    "repositories/todo_list_repository.py",
    "repositories/user_repository.py",
    "security/interfaces.py",
)
CONTROLLERS = files("controllers/*.py", "serializers.py")


def test_the_globs_actually_match_something():
    assert len(INNER_LAYERS) >= 8
    assert len(CONTROLLERS) >= 5


@pytest.mark.parametrize("path", INNER_LAYERS, ids=lambda p: str(p.relative_to(ROOT)))
def test_inner_layers_are_framework_free(path):
    assert not violations(path, FRAMEWORKS + CONCRETE_STORES + ORM_MODELS)


@pytest.mark.parametrize("path", CONTROLLERS, ids=lambda p: str(p.relative_to(ROOT)))
def test_controllers_never_reach_past_the_service_layer(path):
    assert not violations(path, ("repositories", *ORM_MODELS))
