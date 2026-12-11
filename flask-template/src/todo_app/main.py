"""Composition root: the only place that knows how the application fits together.

Every object receives its dependencies through its constructor. Nothing below this
module reads configuration, creates a collaborator, or touches global state.
"""

from __future__ import annotations

import atexit

import click
from flask import Flask
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix

from todo_app.config import Settings
from todo_app.controllers.auth_controller import AuthController
from todo_app.controllers.error_handlers import register_error_handlers
from todo_app.controllers.todo_item_controller import TodoItemController
from todo_app.controllers.todo_list_controller import TodoListController
from todo_app.controllers.user_controller import UserController
from todo_app.repositories.factory import create_database
from todo_app.repositories.protocols import Database
from todo_app.security.access_tokens import JwtAccessTokens
from todo_app.security.authentication_filter import AuthenticationFilter
from todo_app.security.context import SecurityContext
from todo_app.security.passwords import Argon2PasswordHasher
from todo_app.services.todo_item_service import TodoItemService
from todo_app.services.todo_list_service import TodoListService
from todo_app.services.token_service import TokenService
from todo_app.services.user_service import UserService

# Everything else requires a valid access token. Logout is public because holding the
# refresh token is the proof, and it has to work after the access token has expired.
PUBLIC_ENDPOINTS = frozenset({"auth.sign_up", "auth.login", "auth.refresh", "auth.logout"})


def build_app(database: Database, settings: Settings) -> Flask:
    """Wire the object graph on top of an already-connected database."""
    access_tokens = JwtAccessTokens(secret=settings.jwt_secret, ttl=settings.access_token_ttl)
    security_context = SecurityContext()

    user_service = UserService(database.users, Argon2PasswordHasher())
    token_service = TokenService(database.refresh_tokens, access_tokens, settings.refresh_token_ttl)
    todo_list_service = TodoListService(database.todo_lists)
    todo_item_service = TodoItemService(database.todo_items, database.todo_lists)

    auth_controller = AuthController(user_service, token_service)

    app = Flask(__name__)
    if settings.trusted_proxy_count:
        # Without this, rate limits see the proxy's address and every client shares a bucket.
        app.wsgi_app = ProxyFix(  # type: ignore[method-assign]
            app.wsgi_app, x_for=settings.trusted_proxy_count
        )

    app.before_request(AuthenticationFilter(access_tokens, security_context, PUBLIC_ENDPOINTS))
    limiter = Limiter(
        get_remote_address,
        app=app,
        storage_uri=settings.rate_limit_storage_url,
        headers_enabled=True,
    )
    limiter.limit(settings.auth_rate_limit)(auth_controller)

    app.register_blueprint(auth_controller)
    app.register_blueprint(UserController(user_service, security_context))
    app.register_blueprint(TodoListController(todo_list_service, security_context))
    app.register_blueprint(TodoItemController(todo_item_service, security_context))
    register_error_handlers(app)

    @app.cli.command("initialize-database")
    def initialize_database() -> None:
        """Apply migrations or create indexes. Run once per release when AUTO_MIGRATE is off."""
        database.initialize()
        click.echo("Database is up to date")

    @app.cli.command("purge-expired-tokens")
    def purge_expired_tokens() -> None:
        """Delete expired refresh tokens. Run this on a schedule."""
        click.echo(f"Deleted {token_service.purge_expired()} expired refresh tokens")

    return app


def create_app() -> Flask:
    """Application factory used by `flask --app todo_app.main run` and WSGI servers."""
    settings = Settings.from_env()
    database = create_database(settings.database_url)
    if settings.auto_migrate:
        # Convenient for one process, but workers starting together would race on the schema.
        database.initialize()
    atexit.register(database.close)
    return build_app(database, settings)


if __name__ == "__main__":
    create_app().run()
