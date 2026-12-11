"""Refresh token domain entity."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Self

from todo_app.domain.entity import Entity, new_id, utc_now


@dataclass(frozen=True, kw_only=True)
class RefreshToken(Entity):
    """One issued refresh token. Only its hash is stored, never the token itself.

    Every token descended from one login shares a `family_id`, so a stolen token can be
    answered by revoking that whole session without touching the user's other devices.
    """

    user_id: str
    family_id: str
    token_hash: str = field(repr=False)
    expires_at: datetime
    revoked_at: datetime | None = None

    @classmethod
    def create(cls, *, user_id: str, family_id: str, token_hash: str, expires_at: datetime) -> Self:
        now = utc_now()
        return cls(
            id=new_id(),
            user_id=user_id,
            family_id=family_id,
            token_hash=token_hash,
            expires_at=expires_at,
            created_at=now,
            updated_at=now,
        )
