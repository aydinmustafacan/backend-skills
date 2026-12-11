"""The contract every user store must honour."""

from abc import ABC, abstractmethod
from uuid import UUID

from users.domain import User


class UserRepository(ABC):
    @abstractmethod
    def add(self, user: User) -> None:
        """Persist a new user.

        Raises UsernameAlreadyTaken if the username exists. Uniqueness is enforced
        here, by the store, because a check in the service would be racy.
        """

    @abstractmethod
    def find_by_id(self, user_id: UUID) -> User | None: ...

    @abstractmethod
    def find_by_username(self, username: str) -> User | None: ...
