"""Registration, login and token authentication."""

from dataclasses import dataclass

from users.domain import (
    InvalidCredentials,
    InvalidToken,
    User,
    validate_password,
    validate_username,
)
from users.repositories.user_repository import UserRepository
from users.security.interfaces import PasswordHasher, TokenProvider


@dataclass(frozen=True, slots=True)
class AccessToken:
    access_token: str
    expires_in: int
    token_type: str = "Bearer"


class AuthService:
    def __init__(
        self,
        user_repository: UserRepository,
        password_hasher: PasswordHasher,
        token_provider: TokenProvider,
    ) -> None:
        self._users = user_repository
        self._hasher = password_hasher
        self._tokens = token_provider

    def register(self, username: str, password: str) -> User:
        validate_username(username)
        validate_password(password)
        user = User.create(username, self._hasher.hash(password))
        self._users.add(user)
        return user

    def login(self, username: str, password: str) -> AccessToken:
        user = self._users.find_by_username(username)
        if user is None:
            # Burn the same time as a real check, so response timing doesn't
            # reveal which usernames exist.
            self._hasher.hash(password)
            raise InvalidCredentials()
        if not self._hasher.verify(password, user.password_hash):
            raise InvalidCredentials()
        return AccessToken(
            access_token=self._tokens.issue(user.id),
            expires_in=self._tokens.ttl_seconds,
        )

    def authenticate(self, token: str) -> User:
        user_id = self._tokens.verify(token)
        user = self._users.find_by_id(user_id) if user_id else None
        if user is None:
            raise InvalidToken()
        return user
