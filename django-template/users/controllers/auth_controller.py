from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from core.http.controller import Controller
from users.serializers import AccessTokenResponse, CredentialsRequest, UserResponse
from users.services.auth_service import AuthService


@extend_schema(tags=["auth"])
class AuthController(Controller):
    auth_service: AuthService = None  # as_view() placeholder, see Controller.

    def __init__(self, *, auth_service: AuthService, **kwargs) -> None:
        super().__init__(**kwargs)
        self._auth_service = auth_service

    @extend_schema(request=CredentialsRequest, responses={201: UserResponse}, auth=[])
    def register(self, request: Request) -> Response:
        body = self.validated(CredentialsRequest, request.data)
        user = self._auth_service.register(body["username"], body["password"])
        return Response(UserResponse(user).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=CredentialsRequest, responses={200: AccessTokenResponse}, auth=[])
    def login(self, request: Request) -> Response:
        body = self.validated(CredentialsRequest, request.data)
        token = self._auth_service.login(body["username"], body["password"])
        return Response(AccessTokenResponse(token).data)

    @extend_schema(responses={200: UserResponse})
    def me(self, request: Request) -> Response:
        return Response(UserResponse(request.user.user).data)
