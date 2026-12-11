"""Security capabilities AuthService needs, expressed as interfaces."""

from abc import ABC, abstractmethod
from uuid import UUID


class PasswordHasher(ABC):
    @abstractmethod
    def hash(self, password: str) -> str: ...

    @abstractmethod
    def verify(self, password: str, password_hash: str) -> bool: ...


class TokenProvider(ABC):
    @property
    @abstractmethod
    def ttl_seconds(self) -> int: ...

    @abstractmethod
    def issue(self, user_id: UUID) -> str: ...

    @abstractmethod
    def verify(self, token: str) -> UUID | None:
        """Return the user id for a valid token, or None if invalid or expired."""
