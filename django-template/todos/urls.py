from django.urls import path

from config.container import get_container
from todos.controllers.todo_item_controller import TodoItemController
from todos.controllers.todo_list_controller import TodoListController

container = get_container()
list_deps = {
    "todo_list_service": container.todo_list_service,
    "authentication_classes": container.authentication_classes,
}
item_deps = {
    "todo_item_service": container.todo_item_service,
    "authentication_classes": container.authentication_classes,
}

urlpatterns = [
    path(
        "",
        TodoListController.as_view({"get": "list", "post": "create"}, **list_deps),
        name="todo-lists",
    ),
    path(
        "<uuid:list_id>/",
        TodoListController.as_view(
            {"get": "retrieve", "patch": "partial_update", "delete": "destroy"}, **list_deps
        ),
        name="todo-list-detail",
    ),
    path(
        "<uuid:list_id>/items/",
        TodoItemController.as_view({"get": "list", "post": "create"}, **item_deps),
        name="todo-items",
    ),
    path(
        "<uuid:list_id>/items/<uuid:item_id>/",
        TodoItemController.as_view(
            {"get": "retrieve", "patch": "partial_update", "delete": "destroy"}, **item_deps
        ),
        name="todo-item-detail",
    ),
]
