import logging
from datetime import timedelta

from app.core.settings import Environment

log = logging.getLogger(__name__)

MIN_SECRET_BYTES = 32
MIN_PASSWORD_LENGTH = 12


class SecurityConfig:
    """Every setting is optional. Without ``JWT_SECRET`` the app boots, but login and every protected route
    answer 503 (fail closed). A value that is set but invalid stops the boot. There is no default secret."""

    def __init__(self, environment: Environment) -> None:
        self.jwt_secret = environment.get("JWT_SECRET")
        if self.jwt_secret is None:
            log.warning("JWT_SECRET is not set: login and protected routes will answer 503")
        elif len(self.jwt_secret.encode()) < MIN_SECRET_BYTES:
            raise ValueError(f"JWT_SECRET must be at least {MIN_SECRET_BYTES} bytes")

        self.access_token_ttl = timedelta(seconds=environment.get_int("JWT_ACCESS_TTL_SECONDS", 15 * 60))
        self.refresh_token_ttl = timedelta(
            seconds=environment.get_int("REFRESH_TOKEN_TTL_SECONDS", 30 * 24 * 60 * 60)
        )

        self.admin_email = environment.get("ADMIN_EMAIL")
        self.admin_password = environment.get("ADMIN_PASSWORD")
        if (self.admin_email is None) != (self.admin_password is None):
            raise ValueError("ADMIN_EMAIL and ADMIN_PASSWORD must be set together")
        if self.admin_password is not None and len(self.admin_password) < MIN_PASSWORD_LENGTH:
            raise ValueError(f"ADMIN_PASSWORD must have at least {MIN_PASSWORD_LENGTH} characters")
