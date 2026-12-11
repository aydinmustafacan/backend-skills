"""Security implementations built on Django utilities. Neither touches the database,
so they keep working whichever repository backend is injected."""

from uuid import UUID

from django.contrib.auth.hashers import check_password, make_password
from django.core import signing

from users.security.interfaces import PasswordHasher, TokenProvider

_TOKEN_SALT = "users.access-token"


class DjangoPasswordHasher(PasswordHasher):
    def hash(self, password: str) -> str:
        return make_password(password)

    def verify(self, password: str, password_hash: str) -> bool:
        return check_password(password, password_hash)


class SignedTokenProvider(TokenProvider):
    """Stateless, timestamped tokens signed with SECRET_KEY."""

    def __init__(self, ttl_seconds: int) -> None:
        self._ttl_seconds = ttl_seconds

    @property
    def ttl_seconds(self) -> int:
        return self._ttl_seconds

    def issue(self, user_id: UUID) -> str:
        return signing.dumps(str(user_id), salt=_TOKEN_SALT)

    def verify(self, token: str) -> UUID | None:
        try:
            return UUID(signing.loads(token, salt=_TOKEN_SALT, max_age=self._ttl_seconds))
        except (signing.BadSignature, ValueError):
            return None
