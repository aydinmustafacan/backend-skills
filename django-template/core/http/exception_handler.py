"""Turns every error into one JSON shape: {"error": {"code", "message", "details"?}}."""

from typing import Any

from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.exceptions import ValidationError as DrfValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from core.exceptions import (
    AuthenticationError,
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationError,
)

_STATUS_BY_ERROR = {
    ValidationError: status.HTTP_400_BAD_REQUEST,
    AuthenticationError: status.HTTP_401_UNAUTHORIZED,
    NotFoundError: status.HTTP_404_NOT_FOUND,
    ConflictError: status.HTTP_409_CONFLICT,
}


def _error_body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    error = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"error": error}


def _status_for(exc: DomainError) -> int:
    for error_type, http_status in _STATUS_BY_ERROR.items():
        if isinstance(exc, error_type):
            return http_status
    return status.HTTP_400_BAD_REQUEST


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, DomainError):
        return Response(_error_body(exc.code, exc.message), status=_status_for(exc))

    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # Unexpected error: let Django log it and return a 500.

    if isinstance(exc, DrfValidationError):
        response.data = _error_body("validation_error", "Invalid request.", response.data)
    elif isinstance(exc, APIException):
        response.data = _error_body(exc.default_code, str(exc.detail))
    else:  # Http404 / PermissionDenied raised by Django itself.
        response.data = _error_body("error", str(response.data.get("detail", "")))
    return response
