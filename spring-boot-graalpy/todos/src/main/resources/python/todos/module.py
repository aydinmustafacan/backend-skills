from todos.controller import TodoController
from todos.ports import NoShoppingList, ShoppingList
from todos.repository import TodoRepository
from todos.service import TodoService

DEPENDS = ("core", "security")


def configure(container):
    container.bind(TodoRepository).bind(TodoService).bind(TodoController)
    container.bind(ShoppingList, NoShoppingList)  # default; general overrides it with an adapter


CONTROLLERS = (TodoController,)

INDEXES = (
    ("todos", {"owner_id": 1}, {}),
)

WARMUP = (
    ("POST", "/todos", {"owner_id": 1, "title": "Warm up", "tags": ["demo"]}),
    ("GET", "/todos", None),
    ("GET", "/todos/1", None),
    ("POST", "/todos/1/complete", None),
)
