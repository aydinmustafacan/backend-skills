"""Turn exceptions into JSON error responses, so controllers contain no error handling."""

from __future__ import annotations

from flask import Flask
from flask.typing import ResponseReturnValue
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException, InternalServerError

from todo_app.domain.errors import AuthenticationError, ConflictError, NotFoundError


def register_error_handlers(app: Flask) -> None:
    app.register_error_handler(AuthenticationError, _handle_authentication_error)
    app.register_error_handler(ConflictError, _handle_conflict)
    app.register_error_handler(NotFoundError, _handle_not_found)
    app.register_error_handler(ValidationError, _handle_validation_error)
    app.register_error_handler(HTTPException, _handle_http_exception)


def _handle_authentication_error(error: AuthenticationError) -> ResponseReturnValue:
    body = {"error": {"code": "unauthorized", "message": str(error)}}
    return body, 401, {"WWW-Authenticate": "Bearer"}


def _handle_conflict(error: ConflictError) -> ResponseReturnValue:
    return {"error": {"code": "conflict", "message": str(error)}}, 409


def _handle_not_found(error: NotFoundError) -> ResponseReturnValue:
    return {"error": {"code": "not_found", "message": str(error)}}, 404


def _handle_validation_error(error: ValidationError) -> ResponseReturnValue:
    details = error.errors(include_url=False, include_context=False, include_input=False)
    body = {"code": "validation_error", "message": "Invalid request", "details": details}
    return {"error": body}, 422


def _handle_http_exception(error: HTTPException) -> ResponseReturnValue:
    # Flask passes unhandled exceptions here as InternalServerError after logging them.
    # Its description is generic, so no internals reach the client.
    status = error.code or InternalServerError.code
    return {"error": {"code": _slug(error.name), "message": error.description}}, status


def _slug(name: str) -> str:
    return name.lower().replace(" ", "_")
