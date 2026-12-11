"""Composition root: the one place that knows which implementation goes where.

Every object is built here by calling its constructor by hand, so this file reads as
the application's dependency graph. No scanning, no reflection, no DI framework.

To add a store (say MongoDB): implement the repository interfaces, add a factory
below, register it in _REPOSITORY_BACKENDS and set REPOSITORY_BACKEND. Services and
controllers stay untouched.
"""

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from todos.repositories.django_todo_item_repository import DjangoTodoItemRepository
from todos.repositories.django_todo_list_repository import DjangoTodoListRepository
from todos.repositories.in_memory_todo_item_repository import InMemoryTodoItemRepository
from todos.repositories.in_memory_todo_list_repository import InMemoryTodoListRepository
from todos.repositories.in_memory_todo_store import InMemoryTodoStore
from todos.repositories.todo_item_repository import TodoItemRepository
from todos.repositories.todo_list_repository import TodoListRepository
from todos.services.todo_item_service import TodoItemService
from todos.services.todo_list_service import TodoListService
from users.authentication import BearerAuthentication
from users.repositories.django_user_repository import DjangoUserRepository
from users.repositories.in_memory_user_repository import InMemoryUserRepository
from users.repositories.user_repository import UserRepository
from users.security.django_security import DjangoPasswordHasher, SignedTokenProvider
from users.services.auth_service import AuthService


@dataclass(frozen=True, slots=True)
class Repositories:
    users: UserRepository
    todo_lists: TodoListRepository
    todo_items: TodoItemRepository


def _django_repositories() -> Repositories:
    return Repositories(
        users=DjangoUserRepository(),
        todo_lists=DjangoTodoListRepository(),
        todo_items=DjangoTodoItemRepository(),
    )


def _in_memory_repositories() -> Repositories:
    store = InMemoryTodoStore()
    return Repositories(
        users=InMemoryUserRepository(),
        todo_lists=InMemoryTodoListRepository(store),
        todo_items=InMemoryTodoItemRepository(store),
    )


_REPOSITORY_BACKENDS: dict[str, Callable[[], Repositories]] = {
    "django": _django_repositories,
    "memory": _in_memory_repositories,
}


@dataclass(frozen=True, slots=True)
class Container:
    auth_service: AuthService
    todo_list_service: TodoListService
    todo_item_service: TodoItemService
    authenticator: BearerAuthentication

    @property
    def authentication_classes(self) -> list[Callable[[], BearerAuthentication]]:
        """DRF builds authenticators by calling each entry with no arguments, so a
        factory returning our pre-wired instance keeps constructor injection intact."""
        return [lambda: self.authenticator]


def build_container(backend: str) -> Container:
    if backend not in _REPOSITORY_BACKENDS:
        raise ImproperlyConfigured(
            f"Unknown REPOSITORY_BACKEND {backend!r}. Options: {sorted(_REPOSITORY_BACKENDS)}"
        )
    repositories = _REPOSITORY_BACKENDS[backend]()

    auth_service = AuthService(
        user_repository=repositories.users,
        password_hasher=DjangoPasswordHasher(),
        token_provider=SignedTokenProvider(ttl_seconds=settings.AUTH_TOKEN_TTL_SECONDS),
    )
    todo_list_service = TodoListService(todo_list_repository=repositories.todo_lists)
    todo_item_service = TodoItemService(
        todo_item_repository=repositories.todo_items,
        todo_list_service=todo_list_service,
    )

    return Container(
        auth_service=auth_service,
        todo_list_service=todo_list_service,
        todo_item_service=todo_item_service,
        authenticator=BearerAuthentication(auth_service=auth_service),
    )


@cache
def get_container() -> Container:
    """The application-wide container. Services are stateless, so one instance of
    each (Spring's singleton scope) is shared by every request."""
    return build_container(settings.REPOSITORY_BACKEND)
