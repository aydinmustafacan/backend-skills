from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import timedelta

DEFAULT_DATABASE_URL = "sqlite:///todo.db"
MIN_JWT_SECRET_LENGTH = 32


def database_url_from_env() -> str:
    """Separate from Settings so that running migrations doesn't need the app's secrets."""
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


@dataclass(frozen=True, kw_only=True)
class Settings:
    database_url: str
    jwt_secret: str = field(repr=False)
    access_token_ttl: timedelta = timedelta(minutes=15)
    refresh_token_ttl: timedelta = timedelta(days=30)
    auth_rate_limit: str = "10 per minute"
    rate_limit_storage_url: str = "memory://"
    trusted_proxy_count: int = 0
    auto_migrate: bool = True

    @classmethod
    def from_env(cls) -> Settings:
        """There is deliberately no default secret: a known key would let anyone forge tokens."""
        jwt_secret = os.environ.get("JWT_SECRET", "")
        if len(jwt_secret) < MIN_JWT_SECRET_LENGTH:
            raise ValueError(f"JWT_SECRET must be at least {MIN_JWT_SECRET_LENGTH} characters")
        return cls(
            database_url=database_url_from_env(),
            jwt_secret=jwt_secret,
            access_token_ttl=timedelta(
                seconds=int(os.environ.get("ACCESS_TOKEN_TTL_SECONDS", 15 * 60))
            ),
            refresh_token_ttl=timedelta(
                seconds=int(os.environ.get("REFRESH_TOKEN_TTL_SECONDS", 30 * 24 * 60 * 60))
            ),
            auth_rate_limit=os.environ.get("AUTH_RATE_LIMIT", "10 per minute"),
            rate_limit_storage_url=os.environ.get("RATE_LIMIT_STORAGE_URL", "memory://"),
            trusted_proxy_count=int(os.environ.get("TRUSTED_PROXY_COUNT", 0)),
            auto_migrate=os.environ.get("AUTO_MIGRATE", "true").lower() != "false",
        )
