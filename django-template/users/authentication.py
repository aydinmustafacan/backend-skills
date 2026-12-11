"""Bridges `Authorization: Bearer <token>` to AuthService."""

from dataclasses import dataclass
from typing import ClassVar
from uuid import UUID

from drf_spectacular.extensions import OpenApiAuthenticationExtension
from drf_spectacular.plumbing import build_bearer_security_scheme_object
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request

from users.domain import InvalidToken, User
from users.services.auth_service import AuthService


@dataclass(frozen=True, slots=True)
class Principal:
    """What ends up on ``request.user``. Keeps DRF's ``is_authenticated`` flag off the
    domain entity."""

    user: User
    is_authenticated: ClassVar[bool] = True

    @property
    def id(self) -> UUID:
        return self.user.id


class BearerAuthentication(BaseAuthentication):
    keyword = b"bearer"

    def __init__(self, auth_service: AuthService) -> None:
        self._auth_service = auth_service

    def authenticate(self, request: Request) -> tuple[Principal, str] | None:
        parts = get_authorization_header(request).split()
        if not parts or parts[0].lower() != self.keyword:
            return None
        if len(parts) != 2:
            raise AuthenticationFailed("Malformed Authorization header.")

        token = parts[1].decode("latin-1")
        try:
            return Principal(self._auth_service.authenticate(token)), token
        except InvalidToken as exc:
            raise AuthenticationFailed(exc.message) from exc

    def authenticate_header(self, request: Request) -> str:
        return "Bearer"  # Makes DRF answer 401 instead of 403.


class BearerAuthenticationScheme(OpenApiAuthenticationExtension):
    """Adds the "Authorize" button to Swagger UI."""

    target_class = BearerAuthentication
    name = "bearerAuth"

    def get_security_definition(self, auto_schema):
        return build_bearer_security_scheme_object("Authorization", "Bearer")
