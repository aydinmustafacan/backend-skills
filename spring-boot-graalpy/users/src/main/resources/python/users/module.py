from users.controller import UserController
from users.repository import UserRepository
from users.service import UserService

DEPENDS = ("core", "security")


def configure(container):
    container.bind(UserRepository).bind(UserService).bind(UserController)


CONTROLLERS = (UserController,)

INDEXES = (
    ("users", {"email": 1}, {"unique": True}),
)

WARMUP = (
    ("POST", "/users", {"name": "Warm Up", "email": "warmup@example.com"}),  # 201 first, then 409
    ("GET", "/users", None),
    ("GET", "/users/1", None),
    ("PUT", "/users/1", {"name": "Warmed Up"}),
)
