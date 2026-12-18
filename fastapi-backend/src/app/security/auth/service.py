import hashlib
import secrets
from uuid import uuid4

from app.core.clock import Clock
from app.core.errors import UnauthorizedError
from app.security.access_tokens import AccessTokens
from app.security.auth.model import IssuedTokens, RefreshToken
from app.security.auth.repository import RefreshTokenRepository
from app.security.config import SecurityConfig
from app.security.users.model import User
from app.security.users.service import UserService

INVALID_REFRESH_TOKEN = "invalid refresh token"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class TokenService:
    """Access tokens are JWTs; refresh tokens are random, stored hashed, and work once.

    Using a refresh token replaces it with a new one of the same family. Presenting a token that was already
    used means it was copied, so every token of that login is revoked.
    """

    def __init__(
        self,
        repository: RefreshTokenRepository,
        access_tokens: AccessTokens,
        users: UserService,
        config: SecurityConfig,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._access_tokens = access_tokens
        self._users = users
        self._config = config
        self._clock = clock

    async def login(self, email: str, password: str) -> IssuedTokens:
        user = await self._users.verify_credentials(email, password)
        return await self._issue(user, family_id=str(uuid4()))

    async def refresh(self, raw_token: str) -> IssuedTokens:
        token = await self._valid_token(raw_token)
        if token.used or not await self._repository.mark_used(token.id):
            await self._repository.revoke_family(token.family_id)
            raise UnauthorizedError(INVALID_REFRESH_TOKEN)
        user = await self._users.get(token.user_id)
        return await self._issue(user, family_id=token.family_id)

    async def logout(self, raw_token: str) -> None:
        token = await self._repository.find_by_hash(_hash(raw_token))
        if token is not None:
            await self._repository.revoke_family(token.family_id)

    async def _valid_token(self, raw_token: str) -> RefreshToken:
        token = await self._repository.find_by_hash(_hash(raw_token))
        if token is None or token.revoked or token.expires_at <= self._clock.now():
            raise UnauthorizedError(INVALID_REFRESH_TOKEN)
        return token

    async def _issue(self, user: User, family_id: str) -> IssuedTokens:
        # Signed first: without JWT_SECRET this raises NotConfiguredError before anything is stored.
        access_token = self._access_tokens.issue(user.id, user.roles)
        raw_refresh = secrets.token_urlsafe(32)
        await self._repository.insert(
            RefreshToken(
                user_id=user.id,
                family_id=family_id,
                token_hash=_hash(raw_refresh),
                expires_at=self._clock.now() + self._config.refresh_token_ttl,
            )
        )
        return IssuedTokens(access_token, raw_refresh, self._access_tokens.ttl_seconds)
