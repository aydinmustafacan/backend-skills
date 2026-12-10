"""The framework every feature module builds on: DI, web routing, persistence, domain errors."""
from core.db import Repository, retry_on_conflict
from core.di import Container, DependencyError, Lazy
from core.errors import (ConcurrentModificationError, ConflictError, DomainError, DuplicateKeyError, ForbiddenError,
                         NotConfiguredError, NotFoundError, UnauthorizedError, ValidationError)
from core.settings import ConfigurationError, Settings
from core.store import DocumentStore, InMemoryStore
from core.web import (WARMUP, Controller, Request, Response, RoutePolicy, created, delete, get, no_content, post,
                      put)

__all__ = [
    "Repository", "retry_on_conflict", "DocumentStore", "InMemoryStore", "ConfigurationError", "Settings",
    "Container", "DependencyError", "Lazy",
    "ConcurrentModificationError", "ConflictError", "DomainError", "DuplicateKeyError", "NotFoundError",
    "NotConfiguredError", "ValidationError", "ForbiddenError", "UnauthorizedError",
    "WARMUP", "Controller", "Request", "Response", "RoutePolicy", "created", "delete", "get", "no_content", "post", "put",
]
