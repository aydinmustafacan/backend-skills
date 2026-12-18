from copy import deepcopy

from app.core.errors import DuplicateError
from app.security.users.model import User
from app.security.users.repository import UserRepository


class InMemoryUserRepository(UserRepository):
    """Keeps users in a dict: data is lost on restart and not shared between worker processes."""

    def __init__(self) -> None:
        self._users: dict[str, User] = {}

    async def insert(self, user: User) -> User:
        if any(existing.email == user.email for existing in self._users.values()):
            raise DuplicateError("a user with this email already exists")
        self._users[user.id] = deepcopy(user)
        return deepcopy(user)

    async def update(self, user: User) -> User:
        self._users[user.id] = deepcopy(user)
        return deepcopy(user)

    async def find(self, user_id: str) -> User | None:
        return deepcopy(self._users.get(user_id))

    async def find_by_email(self, email: str) -> User | None:
        found = next((user for user in self._users.values() if user.email == email), None)
        return deepcopy(found)
