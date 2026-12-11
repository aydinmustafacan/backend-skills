from __future__ import annotations

from todo_app.domain.entity import new_id
from todo_app.domain.errors import InvalidCredentialsError, UserNotFoundError
from todo_app.domain.user import User, normalize_email
from todo_app.repositories.protocols import UserRepository
from todo_app.security.passwords import Argon2PasswordHasher


class UserService:
    def __init__(self, users: UserRepository, passwords: Argon2PasswordHasher) -> None:
        self._users = users
        self._passwords = passwords
        self._decoy_hash = passwords.hash(new_id())

    def register(self, *, email: str, password: str) -> User:
        user = User.create(email=email, password_hash=self._passwords.hash(password))
        return self._users.save(user)

    def get(self, user_id: str) -> User:
        user = self._users.get(user_id)
        if user is None:
            raise UserNotFoundError(user_id)
        return user

    def authenticate(self, *, email: str, password: str) -> User:
        user = self._users.get_by_email(normalize_email(email))
        # An unknown email still costs one hash check, so response time doesn't reveal
        # which addresses have accounts.
        password_hash = self._decoy_hash if user is None else user.password_hash
        verified = self._passwords.verify(password_hash, password)
        if user is None or not verified:
            raise InvalidCredentialsError
        return user
