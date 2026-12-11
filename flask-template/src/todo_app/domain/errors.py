"""Domain errors. The controller layer maps these to HTTP responses."""


class DomainError(Exception):
    """Base class for expected, business-level failures."""


class NotFoundError(DomainError):
    """A requested entity does not exist."""


class TodoListNotFoundError(NotFoundError):
    def __init__(self, list_id: str) -> None:
        super().__init__(f"To-do list '{list_id}' not found")


class TodoItemNotFoundError(NotFoundError):
    def __init__(self, item_id: str) -> None:
        super().__init__(f"To-do item '{item_id}' not found")


class UserNotFoundError(NotFoundError):
    def __init__(self, user_id: str) -> None:
        super().__init__(f"User '{user_id}' not found")


class ConflictError(DomainError):
    """The request clashes with existing state."""


class EmailAlreadyRegisteredError(ConflictError):
    def __init__(self, email: str) -> None:
        super().__init__(f"Email '{email}' is already registered")


class AuthenticationError(DomainError):
    """The caller could not be identified."""


class InvalidCredentialsError(AuthenticationError):
    def __init__(self) -> None:
        super().__init__("Invalid email or password")


class InvalidTokenError(AuthenticationError):
    """Deliberately one message for every cause, so a caller can't probe token state."""

    def __init__(self) -> None:
        super().__init__("Missing, invalid or expired token")
