from core import ConflictError, DuplicateKeyError, NotFoundError, ValidationError
from users.models import User
from users.repository import UserRepository


class UserService:
    def __init__(self, users: UserRepository):
        self._users = users

    def register(self, name: str, email: str) -> User:
        name, email = name.strip(), email.strip().lower()
        if not name:
            raise ValidationError("name must not be empty")
        if "@" not in email:
            raise ValidationError(f"'{email}' is not an email address")
        if self._users.find_by_email(email):
            raise ConflictError(f"email {email} is already registered")
        try:
            return self._users.save(User(name, email))
        except DuplicateKeyError:  # lost a race to a concurrent registration; the unique index caught it
            raise ConflictError(f"email {email} is already registered") from None

    def get(self, user_id: int) -> User:
        user = self._users.find(user_id)
        if user is None:
            raise NotFoundError.of("user", user_id)
        return user

    def list_all(self) -> list[User]:
        return self._users.find_all()

    def rename(self, user_id: int, name: str) -> User:
        if not name.strip():
            raise ValidationError("name must not be empty")
        user = self.get(user_id)
        user.name = name.strip()
        return self._users.save(user)

    def remove(self, user_id: int) -> None:
        if not self._users.delete(user_id):
            raise NotFoundError.of("user", user_id)
