from abc import ABC, abstractmethod

from app.security.users.model import User


class UserRepository(ABC):
    @abstractmethod
    async def insert(self, user: User) -> User:
        """Raises DuplicateError when the email is taken (a unique index in a database)."""

    @abstractmethod
    async def update(self, user: User) -> User: ...

    @abstractmethod
    async def find(self, user_id: str) -> User | None: ...

    @abstractmethod
    async def find_by_email(self, email: str) -> User | None: ...
