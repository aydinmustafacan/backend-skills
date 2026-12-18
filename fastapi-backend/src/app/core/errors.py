"""Domain errors. Services raise these, never HTTP exceptions; ``app.core.web`` maps them to statuses."""


class AppError(Exception):
    status_code = 500

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class BadRequestError(AppError):
    status_code = 400


class UnauthorizedError(AppError):
    status_code = 401

    def __init__(self, message: str = "authentication required") -> None:
        super().__init__(message)


class ForbiddenError(AppError):
    status_code = 403


class NotFoundError(AppError):
    """Also used for another user's entity, so that its existence is not revealed."""

    status_code = 404

    def __init__(self, resource: str) -> None:
        super().__init__(f"{resource} not found")


class ConflictError(AppError):
    status_code = 409


class DuplicateError(ConflictError):
    """Raised by a repository when a unique constraint is violated."""

    def __init__(self, message: str = "already exists") -> None:
        super().__init__(message)


class ConcurrentModificationError(ConflictError):
    """Raised by a repository when an optimistic-locking write finds a newer version."""

    def __init__(self) -> None:
        super().__init__("the resource was modified concurrently, try again")


class NotConfiguredError(AppError):
    """A feature whose setting is missing. The app still boots; only that feature answers 503."""

    status_code = 503

    def __init__(self, setting: str) -> None:
        super().__init__(f"this feature is not configured: {setting} is not set")
