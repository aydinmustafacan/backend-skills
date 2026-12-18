from fastapi import Response, status

from app.core.web import Controller, get, post
from app.security.auth.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.security.auth.service import TokenService
from app.security.guard import CurrentPrincipal, public
from app.security.users.model import User
from app.security.users.service import UserService


def _user_response(user: User) -> UserResponse:
    return UserResponse(id=user.id, email=user.email, roles=sorted(user.roles))


class AuthController(Controller):
    prefix = "/auth"
    tags = ("auth",)

    def __init__(self, users: UserService, tokens: TokenService) -> None:
        self._users = users
        self._tokens = tokens

    @public
    @post("/register", status_code=status.HTTP_201_CREATED)
    async def register(self, body: RegisterRequest) -> UserResponse:
        return _user_response(await self._users.register(body.email, body.password))

    @public
    @post("/login")
    async def login(self, body: LoginRequest) -> TokenResponse:
        return TokenResponse.model_validate(await self._tokens.login(body.email, body.password))

    @public
    @post("/refresh")
    async def refresh(self, body: RefreshRequest) -> TokenResponse:
        return TokenResponse.model_validate(await self._tokens.refresh(body.refresh_token))

    @public  # the refresh token in the body is the credential
    @post("/logout", status_code=status.HTTP_204_NO_CONTENT)
    async def logout(self, body: RefreshRequest) -> Response:
        await self._tokens.logout(body.refresh_token)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @get("/me")
    async def me(self, principal: CurrentPrincipal) -> UserResponse:
        return _user_response(await self._users.get(principal.user_id))
