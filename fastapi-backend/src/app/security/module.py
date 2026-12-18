from app.core.database import bind_repository
from app.core.di import Container
from app.core.module import Module
from app.security.access_tokens import AccessTokens
from app.security.auth.controller import AuthController
from app.security.auth.in_memory import InMemoryRefreshTokenRepository
from app.security.auth.repository import RefreshTokenRepository
from app.security.auth.service import TokenService
from app.security.auth.sql import SqlRefreshTokenRepository
from app.security.config import SecurityConfig
from app.security.passwords import PasswordHasher
from app.security.users.in_memory import InMemoryUserRepository
from app.security.users.repository import UserRepository
from app.security.users.service import UserService
from app.security.users.sql import SqlUserRepository


class SecurityModule(Module):
    controllers = (AuthController,)

    def configure(self, container: Container) -> None:
        container.bind(SecurityConfig)
        container.bind(AccessTokens)
        container.bind(PasswordHasher)
        bind_repository(container, UserRepository, sql=SqlUserRepository, in_memory=InMemoryUserRepository)
        bind_repository(
            container,
            RefreshTokenRepository,
            sql=SqlRefreshTokenRepository,
            in_memory=InMemoryRefreshTokenRepository,
        )
        container.bind(UserService)
        container.bind(TokenService)
        container.bind(AuthController)

    async def startup(self, container: Container) -> None:
        config = container.resolve(SecurityConfig)
        if config.admin_email is not None and config.admin_password is not None:
            await container.resolve(UserService).ensure_admin(config.admin_email, config.admin_password)
