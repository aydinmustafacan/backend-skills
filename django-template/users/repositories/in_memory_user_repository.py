"""UserRepository on a dict. For tests and demos: data dies with the process."""

from uuid import UUID

from users.domain import User, UsernameAlreadyTaken
from users.repositories.user_repository import UserRepository


class InMemoryUserRepository(UserRepository):
    def __init__(self) -> None:
        self._users: dict[UUID, User] = {}

    def add(self, user: User) -> None:
        if self.find_by_username(user.username) is not None:
            raise UsernameAlreadyTaken()
        self._users[user.id] = user

    def find_by_id(self, user_id: UUID) -> User | None:
        return self._users.get(user_id)

    def find_by_username(self, username: str) -> User | None:
        return next((u for u in self._users.values() if u.username == username), None)
