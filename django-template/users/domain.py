"""User entity and its rules. Plain Python: no Django, no database."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from core.exceptions import AuthenticationError, ConflictError, ValidationError

MIN_PASSWORD_LENGTH = 8
_USERNAME_PATTERN = re.compile(r"[\w.@+-]{3,150}")


class InvalidCredentials(AuthenticationError):
    code = "invalid_credentials"
    default_message = "Invalid username or password."


class InvalidToken(AuthenticationError):
    code = "invalid_token"
    default_message = "The access token is invalid or has expired."


class UsernameAlreadyTaken(ConflictError):
    code = "username_taken"
    default_message = "This username is already taken."


def validate_username(username: str) -> None:
    if not _USERNAME_PATTERN.fullmatch(username):
        raise ValidationError(
            "Username must be 3-150 characters: letters, digits and . @ + - _ only."
        )


def validate_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValidationError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")


@dataclass(frozen=True, slots=True)
class User:
    id: UUID
    username: str
    password_hash: str
    created_at: datetime

    @classmethod
    def create(cls, username: str, password_hash: str) -> "User":
        return cls(
            id=uuid4(),
            username=username,
            password_hash=password_hash,
            created_at=datetime.now(UTC),
        )
