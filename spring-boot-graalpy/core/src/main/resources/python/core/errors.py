"""Domain errors raised by services. They know nothing about HTTP; core.web maps them to status codes."""


class DomainError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    @classmethod
    def of(cls, kind: str, key) -> "NotFoundError":
        return cls(f"{kind} {key} not found")


class ValidationError(DomainError):
    pass


class UnauthorizedError(DomainError):
    """No (valid) identity: 401."""


class ForbiddenError(DomainError):
    """The caller is known but not allowed to do this: 403."""


class ConflictError(DomainError):
    pass


class DuplicateKeyError(ConflictError):
    """A unique index rejected a write."""


class ConcurrentModificationError(ConflictError):
    """A versioned entity was changed by someone else since it was read. See core.db.retry_on_conflict."""


class NotConfiguredError(DomainError):
    """The feature needs a setting (a key, an endpoint...) that this deployment does not provide."""
