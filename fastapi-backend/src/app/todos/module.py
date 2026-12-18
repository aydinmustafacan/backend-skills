from app.core.database import bind_repository
from app.core.di import Container
from app.core.module import Module
from app.todos.description import DescriptionService
from app.todos.items.controller import TodoItemController
from app.todos.items.in_memory import InMemoryTodoItemRepository
from app.todos.items.repository import TodoItemRepository
from app.todos.items.service import TodoItemService
from app.todos.items.sql import SqlTodoItemRepository
from app.todos.lists.controller import TodoListController
from app.todos.lists.in_memory import InMemoryTodoListRepository
from app.todos.lists.repository import TodoListRepository
from app.todos.lists.service import TodoListService
from app.todos.lists.sql import SqlTodoListRepository
from app.todos.ports import NoShoppingList, ShoppingList


class TodosModule(Module):
    controllers = (TodoListController, TodoItemController)

    def configure(self, container: Container) -> None:
        container.bind(DescriptionService)
        # lists
        bind_repository(
            container, TodoListRepository, sql=SqlTodoListRepository, in_memory=InMemoryTodoListRepository
        )
        container.bind(TodoListService)
        container.bind(TodoListController)
        # items
        bind_repository(
            container, TodoItemRepository, sql=SqlTodoItemRepository, in_memory=InMemoryTodoItemRepository
        )
        container.bind(TodoItemService)
        container.bind(TodoItemController)
        # port default: general replaces it
        container.bind(ShoppingList, NoShoppingList)
