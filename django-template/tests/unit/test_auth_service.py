"""Service tests inject in-memory repositories through the constructor: no database,
no HTTP, no mocking library. This is what constructor injection buys you."""

from uuid import UUID, uuid4

import pytest

from core.exceptions import ValidationError
from users.domain import InvalidCredentials, InvalidToken, UsernameAlreadyTaken
from users.repositories.in_memory_user_repository import InMemoryUserRepository
from users.security.interfaces import PasswordHasher, TokenProvider
from users.services.auth_service import AuthService


class FakeHasher(PasswordHasher):
    def hash(self, password):
        return f"hashed:{password}"

    def verify(self, password, password_hash):
        return password_hash == f"hashed:{password}"


class FakeTokens(TokenProvider):
    ttl_seconds = 60

    def issue(self, user_id):
        return str(user_id)

    def verify(self, token):
        if token == "bad":
            return None
        if token == "unknown-user":
            return uuid4()
        return UUID(token)


@pytest.fixture
def service():
    return AuthService(InMemoryUserRepository(), FakeHasher(), FakeTokens())


def test_register_stores_a_hash_not_the_password(service):
    user = service.register("alice", "s3cret-pass")
    assert user.password_hash == "hashed:s3cret-pass"


def test_register_rejects_duplicate_username(service):
    service.register("alice", "s3cret-pass")
    with pytest.raises(UsernameAlreadyTaken):
        service.register("alice", "other-pass")


@pytest.mark.parametrize("username", ["ab", "has space", "x" * 151, "new\nline"])
def test_register_rejects_invalid_username(service, username):
    with pytest.raises(ValidationError):
        service.register(username, "s3cret-pass")


def test_register_rejects_short_password(service):
    with pytest.raises(ValidationError):
        service.register("alice", "short")


def test_login_then_authenticate_returns_the_user(service):
    user = service.register("alice", "s3cret-pass")
    token = service.login("alice", "s3cret-pass")
    assert service.authenticate(token.access_token) == user


@pytest.mark.parametrize(
    ("username", "password"), [("alice", "wrong-pass"), ("nobody", "s3cret-pass")]
)
def test_login_fails_identically_for_bad_password_and_unknown_user(service, username, password):
    service.register("alice", "s3cret-pass")
    with pytest.raises(InvalidCredentials):
        service.login(username, password)


@pytest.mark.parametrize("token", ["bad", "unknown-user"])
def test_authenticate_rejects_invalid_token_and_vanished_user(service, token):
    with pytest.raises(InvalidToken):
        service.authenticate(token)
