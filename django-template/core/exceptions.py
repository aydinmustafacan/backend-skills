"""Base error types for business failures.

Services raise these and know nothing about HTTP. The mapping to status codes
lives in one place: core/http/exception_handler.py.
"""


class DomainError(Exception):
    code = "domain_error"
    default_message = "The request could not be completed."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class ValidationError(DomainError):
    code = "validation_error"
    default_message = "The provided data is invalid."


class AuthenticationError(DomainError):
    code = "authentication_failed"
    default_message = "Authentication failed."


class NotFoundError(DomainError):
    code = "not_found"
    default_message = "The resource was not found."


class ConflictError(DomainError):
    code = "conflict"
    default_message = "The request conflicts with existing data."
