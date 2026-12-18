from dataclasses import dataclass, field
from datetime import datetime
from uuid import uuid4


@dataclass(slots=True)
class RefreshToken:
    """Only the SHA-256 of the token is stored. ``family_id`` groups the tokens of one login."""

    user_id: str
    family_id: str
    token_hash: str
    expires_at: datetime
    used: bool = False
    revoked: bool = False
    id: str = field(default_factory=lambda: str(uuid4()))


@dataclass(frozen=True, slots=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    expires_in: int
