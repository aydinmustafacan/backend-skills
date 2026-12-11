from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta

from todo_app.domain.entity import new_id, utc_now
from todo_app.domain.errors import InvalidTokenError
from todo_app.domain.refresh_token import RefreshToken
from todo_app.repositories.protocols import RefreshTokenRepository
from todo_app.security.access_tokens import JwtAccessTokens


@dataclass(frozen=True, kw_only=True)
class TokenPair:
    access_token: str
    refresh_token: str
    expires_in: int


def _hash_token(token: str) -> str:
    # A fast hash is safe here because tokens are random, unlike passwords. It means a
    # database leak exposes nothing that can be replayed.
    return hashlib.sha256(token.encode()).hexdigest()


class TokenService:
    def __init__(
        self,
        refresh_tokens: RefreshTokenRepository,
        access_tokens: JwtAccessTokens,
        refresh_token_ttl: timedelta,
    ) -> None:
        self._refresh_tokens = refresh_tokens
        self._access_tokens = access_tokens
        self._refresh_token_ttl = refresh_token_ttl

    def issue(self, user_id: str) -> TokenPair:
        """Start a new session."""
        return self._issue(user_id, family_id=new_id())

    def refresh(self, token: str) -> TokenPair:
        """Swap a refresh token for a new pair. Each refresh token works exactly once."""
        current = self._refresh_tokens.get_by_hash(_hash_token(token))
        if current is None:
            raise InvalidTokenError

        now = utc_now()
        if current.revoked_at is not None:
            # A spent token came back, so either the client or a thief holds a copy.
            # There is no telling which, so end the session for both.
            self._refresh_tokens.revoke_family(current.family_id, revoked_at=now)
            raise InvalidTokenError
        if current.expires_at <= now:
            raise InvalidTokenError

        # The successor is saved before the current token is spent. Any request that then
        # sees the spent token revokes a family that already contains the successor, so a
        # concurrent replay can't leave a live token behind.
        pair = self._issue(current.user_id, family_id=current.family_id)
        if not self._refresh_tokens.revoke(current.id, revoked_at=now):
            self._refresh_tokens.revoke_family(current.family_id, revoked_at=now)
            raise InvalidTokenError
        return pair

    def revoke(self, token: str) -> None:
        """End the session the token belongs to. An unknown token is not an error."""
        current = self._refresh_tokens.get_by_hash(_hash_token(token))
        if current is not None:
            self._refresh_tokens.revoke_family(current.family_id, revoked_at=utc_now())

    def purge_expired(self) -> int:
        return self._refresh_tokens.delete_expired(before=utc_now())

    def _issue(self, user_id: str, *, family_id: str) -> TokenPair:
        token = secrets.token_urlsafe(32)
        self._refresh_tokens.save(
            RefreshToken.create(
                user_id=user_id,
                family_id=family_id,
                token_hash=_hash_token(token),
                expires_at=utc_now() + self._refresh_token_ttl,
            )
        )
        return TokenPair(
            access_token=self._access_tokens.issue(user_id),
            refresh_token=token,
            expires_in=self._access_tokens.ttl_seconds,
        )
