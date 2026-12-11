from django.urls import path
from rest_framework.permissions import AllowAny

from config.container import get_container
from users.controllers.auth_controller import AuthController

container = get_container()
public = {"auth_service": container.auth_service, "permission_classes": [AllowAny]}

urlpatterns = [
    path("register/", AuthController.as_view({"post": "register"}, **public), name="auth-register"),
    path("login/", AuthController.as_view({"post": "login"}, **public), name="auth-login"),
    path(
        "me/",
        AuthController.as_view(
            {"get": "me"},
            auth_service=container.auth_service,
            authentication_classes=container.authentication_classes,
        ),
        name="auth-me",
    ),
]
