"""Accounts, sessions, the security filter and per-user isolation, on every backend."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from flask import Flask
from flask.testing import FlaskClient

from tests.conftest import PASSWORD, TEST_SETTINGS, unique_email
from todo_app.domain.entity import new_id
from todo_app.domain.todo_list import TodoList
from todo_app.main import PUBLIC_ENDPOINTS, build_app
from todo_app.repositories.protocols import Database
from todo_app.security.access_tokens import ISSUER

AUTH = "/api/v1/auth"
LISTS = "/api/v1/lists"
ME = "/api/v1/users/me"


def register(client: FlaskClient, email: str) -> None:
    response = client.post(f"{AUTH}/register", json={"email": email, "password": PASSWORD})
    assert response.status_code == 201


def login(client: FlaskClient, email: str) -> dict[str, Any]:
    response = client.post(f"{AUTH}/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    body: dict[str, Any] = response.get_json()
    return body


def refresh(client: FlaskClient, token: str) -> Any:
    return client.post(f"{AUTH}/refresh", json={"refresh_token": token})


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def session(anonymous_client: FlaskClient) -> dict[str, Any]:
    """Tokens for a freshly registered user."""
    email = unique_email()
    register(anonymous_client, email)
    return login(anonymous_client, email)


def test_register_returns_the_user_without_secrets(anonymous_client: FlaskClient) -> None:
    email = unique_email()

    response = anonymous_client.post(
        f"{AUTH}/register", json={"email": email, "password": PASSWORD}
    )

    assert response.status_code == 201
    assert response.headers["Location"] == ME
    assert response.get_json()["email"] == email
    assert set(response.get_json()) == {"id", "email", "created_at"}


def test_password_is_stored_hashed(anonymous_client: FlaskClient, database: Database) -> None:
    email = unique_email()
    register(anonymous_client, email)

    user = database.users.get_by_email(email)

    assert user is not None
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash
    assert user.password_hash not in repr(user)


def test_email_is_unique_regardless_of_case(anonymous_client: FlaskClient) -> None:
    email = unique_email()
    register(anonymous_client, email)

    response = anonymous_client.post(
        f"{AUTH}/register", json={"email": email.upper(), "password": PASSWORD}
    )

    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "conflict"


@pytest.mark.parametrize(
    "body",
    [
        {"email": "not-an-email", "password": PASSWORD},
        {"email": "a@example.com", "password": "short"},
        {"email": "a@example.com", "password": "x" * 129},
        {"email": "legacy-owner@example.invalid", "password": PASSWORD},
        {"email": "a@example.com"},
    ],
)
def test_invalid_registrations_are_rejected(
    anonymous_client: FlaskClient, body: dict[str, str]
) -> None:
    assert anonymous_client.post(f"{AUTH}/register", json=body).status_code == 422


def test_validation_errors_do_not_echo_the_password(anonymous_client: FlaskClient) -> None:
    response = anonymous_client.post(
        f"{AUTH}/register", json={"email": "a@example.com", "password": "hunter2"}
    )

    assert "hunter2" not in response.get_data(as_text=True)


def test_login_returns_tokens_that_are_not_cached(anonymous_client: FlaskClient) -> None:
    email = unique_email()
    register(anonymous_client, email)

    response = anonymous_client.post(
        f"{AUTH}/login", json={"email": f"  {email.upper()} ", "password": PASSWORD}
    )

    body = response.get_json()
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == 900
    me = anonymous_client.get(ME, headers=bearer(body["access_token"])).get_json()
    assert me["email"] == email


def test_wrong_password_and_unknown_email_are_indistinguishable(
    anonymous_client: FlaskClient,
) -> None:
    email = unique_email()
    register(anonymous_client, email)

    wrong_password = anonymous_client.post(
        f"{AUTH}/login", json={"email": email, "password": "wrong-password-1"}
    )
    unknown_email = anonymous_client.post(
        f"{AUTH}/login", json={"email": unique_email(), "password": "wrong-password-1"}
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.get_json() == unknown_email.get_json()
    assert wrong_password.headers["WWW-Authenticate"] == "Bearer"


def test_every_route_outside_the_allowlist_requires_a_token(
    app: Flask, anonymous_client: FlaskClient
) -> None:
    """Deny by default: fails if any route, including a future one, is reachable anonymously."""
    protected = [rule for rule in app.url_map.iter_rules() if rule.endpoint not in PUBLIC_ENDPOINTS]
    assert len(protected) >= 12

    for rule in protected:
        url = rule.rule.replace("<list_id>", "x").replace("<item_id>", "x")
        url = url.replace("<path:filename>", "x")
        for method in rule.methods or ():
            response = anonymous_client.open(url, method=method)
            assert response.status_code == 401, f"{method} {url} is not protected"


@pytest.mark.parametrize(
    "header",
    ["", "Bearer", "Bearer ", "Basic dXNlcjpwYXNz", "Bearer not-a-jwt", "Token abc"],
)
def test_malformed_authorization_headers_are_rejected(
    anonymous_client: FlaskClient, header: str
) -> None:
    response = anonymous_client.get(LISTS, headers={"Authorization": header})

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def _claims(**overrides: object) -> dict[str, object]:
    now = datetime.now(UTC)
    claims: dict[str, object] = {
        "sub": "user",
        "iss": ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    return claims | overrides


@pytest.mark.parametrize(
    ("claims", "secret", "algorithm"),
    [
        pytest.param(_claims(), "another-secret-" * 5, "HS256", id="wrong-key"),
        pytest.param(_claims(), TEST_SETTINGS.jwt_secret, "HS512", id="wrong-algorithm"),
        pytest.param(_claims(), None, "none", id="unsigned"),
        pytest.param(
            _claims(exp=datetime.now(UTC) - timedelta(seconds=1)),
            TEST_SETTINGS.jwt_secret,
            "HS256",
            id="expired",
        ),
        pytest.param(
            _claims(iss="someone-else"), TEST_SETTINGS.jwt_secret, "HS256", id="wrong-issuer"
        ),
    ],
)
def test_forged_access_tokens_are_rejected(
    anonymous_client: FlaskClient, claims: dict[str, object], secret: Any, algorithm: str
) -> None:
    token = jwt.encode(claims, secret, algorithm=algorithm)

    assert anonymous_client.get(LISTS, headers=bearer(token)).status_code == 401


@pytest.mark.parametrize("missing", ["sub", "iss", "iat", "exp"])
def test_access_token_missing_a_claim_is_rejected(
    anonymous_client: FlaskClient, missing: str
) -> None:
    claims = _claims()
    del claims[missing]
    token = jwt.encode(claims, TEST_SETTINGS.jwt_secret, algorithm="HS256")

    assert anonymous_client.get(LISTS, headers=bearer(token)).status_code == 401


def test_refresh_token_is_not_accepted_as_an_access_token(
    anonymous_client: FlaskClient, session: dict[str, Any]
) -> None:
    response = anonymous_client.get(LISTS, headers=bearer(session["refresh_token"]))

    assert response.status_code == 401


def test_refresh_rotates_the_token(anonymous_client: FlaskClient, session: dict[str, Any]) -> None:
    response = refresh(anonymous_client, session["refresh_token"])

    body = response.get_json()
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert body["refresh_token"] != session["refresh_token"]
    assert anonymous_client.get(ME, headers=bearer(body["access_token"])).status_code == 200


def test_replaying_a_spent_refresh_token_ends_the_session(
    anonymous_client: FlaskClient, session: dict[str, Any]
) -> None:
    successor = refresh(anonymous_client, session["refresh_token"]).get_json()

    assert refresh(anonymous_client, session["refresh_token"]).status_code == 401
    assert refresh(anonymous_client, successor["refresh_token"]).status_code == 401


def test_replay_leaves_the_users_other_sessions_alone(anonymous_client: FlaskClient) -> None:
    email = unique_email()
    register(anonymous_client, email)
    laptop, phone = login(anonymous_client, email), login(anonymous_client, email)
    refresh(anonymous_client, laptop["refresh_token"])

    refresh(anonymous_client, laptop["refresh_token"])

    assert refresh(anonymous_client, phone["refresh_token"]).status_code == 200


def test_unknown_refresh_token_is_rejected(anonymous_client: FlaskClient) -> None:
    assert refresh(anonymous_client, "unknown").status_code == 401


def test_raw_refresh_token_is_not_stored(
    database: Database, anonymous_client: FlaskClient, session: dict[str, Any]
) -> None:
    assert database.refresh_tokens.get_by_hash(session["refresh_token"]) is None


def test_expired_refresh_token_is_rejected(database: Database) -> None:
    settings = replace(TEST_SETTINGS, refresh_token_ttl=timedelta(seconds=-1))
    client = build_app(database, settings).test_client()
    email = unique_email()
    register(client, email)

    assert refresh(client, login(client, email)["refresh_token"]).status_code == 401


def test_logout_ends_the_session_and_is_repeatable(
    anonymous_client: FlaskClient, session: dict[str, Any]
) -> None:
    body = {"refresh_token": session["refresh_token"]}

    assert anonymous_client.post(f"{AUTH}/logout", json=body).status_code == 204
    assert anonymous_client.post(f"{AUTH}/logout", json=body).status_code == 204

    assert refresh(anonymous_client, session["refresh_token"]).status_code == 401


def test_purge_command_removes_only_expired_tokens(database: Database) -> None:
    settings = replace(TEST_SETTINGS, refresh_token_ttl=timedelta(seconds=-1))
    app = build_app(database, settings)
    client = app.test_client()
    email = unique_email()
    register(client, email)
    expired = login(client, email)["refresh_token"]

    result = app.test_cli_runner().invoke(args=["purge-expired-tokens"])

    assert result.exit_code == 0
    assert "expired refresh tokens" in result.output
    assert refresh(client, expired).status_code == 401


def test_auth_routes_are_rate_limited(database: Database) -> None:
    settings = replace(TEST_SETTINGS, auth_rate_limit="2 per minute")
    client = build_app(database, settings).test_client()
    attempt = {"email": unique_email(), "password": "wrong-password-1"}

    statuses = [client.post(f"{AUTH}/login", json=attempt).status_code for _ in range(3)]
    response = client.post(f"{AUTH}/login", json=attempt)

    assert statuses == [401, 401, 429]
    assert response.get_json()["error"]["code"] == "too_many_requests"
    assert "Retry-After" in response.headers


def test_rate_limit_uses_the_real_client_behind_a_trusted_proxy(database: Database) -> None:
    settings = replace(TEST_SETTINGS, auth_rate_limit="1 per minute", trusted_proxy_count=1)
    client = build_app(database, settings).test_client()
    attempt = {"email": unique_email(), "password": "wrong-password-1"}

    def login_from(address: str) -> int:
        headers = {"X-Forwarded-For": address}
        return client.post(f"{AUTH}/login", json=attempt, headers=headers).status_code

    assert login_from("203.0.113.1") == 401
    assert login_from("203.0.113.1") == 429
    assert login_from("203.0.113.2") == 401


def test_forwarded_header_is_ignored_without_a_trusted_proxy(database: Database) -> None:
    settings = replace(TEST_SETTINGS, auth_rate_limit="1 per minute")
    client = build_app(database, settings).test_client()
    attempt = {"email": unique_email(), "password": "wrong-password-1"}

    def login_claiming(address: str) -> int:
        headers = {"X-Forwarded-For": address}
        return client.post(f"{AUTH}/login", json=attempt, headers=headers).status_code

    assert login_claiming("203.0.113.1") == 401
    assert login_claiming("203.0.113.2") == 429


def test_lists_only_show_the_callers_own(
    client: FlaskClient, make_client: Callable[[], FlaskClient]
) -> None:
    other = make_client()
    mine = client.post(LISTS, json={"name": "Mine"}).get_json()
    other.post(LISTS, json={"name": "Theirs"})

    assert client.get(LISTS).get_json()["data"] == [mine]


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "", None),
        ("patch", "", {"name": "Hijacked"}),
        ("delete", "", None),
        ("get", "/items", None),
        ("post", "/items", {"title": "Planted"}),
        ("get", "/items/{item}", None),
        ("patch", "/items/{item}", {"title": "Hijacked"}),
        ("delete", "/items/{item}", None),
    ],
)
def test_another_users_data_looks_like_it_does_not_exist(
    client: FlaskClient,
    make_client: Callable[[], FlaskClient],
    method: str,
    path: str,
    body: dict[str, str] | None,
) -> None:
    todo_list = client.post(LISTS, json={"name": "Private"}).get_json()
    item = client.post(f"{LISTS}/{todo_list['id']}/items", json={"title": "Secret"}).get_json()
    list_url = f"{LISTS}/{todo_list['id']}"
    intruder = make_client()

    response = getattr(intruder, method)(f"{list_url}{path.format(item=item['id'])}", json=body)

    assert response.status_code == 404
    assert client.get(list_url).get_json() == todo_list
    assert client.get(f"{list_url}/items").get_json()["data"] == [item]


def test_create_list_ignores_a_client_supplied_owner(client: FlaskClient) -> None:
    response = client.post(LISTS, json={"name": "x", "owner_id": new_id()})

    assert response.status_code == 422


def test_list_is_saved_with_the_authenticated_owner(
    client: FlaskClient, database: Database
) -> None:
    me = client.get(ME).get_json()
    created = client.post(LISTS, json={"name": "Groceries"}).get_json()

    stored = database.todo_lists.get(created["id"])

    assert isinstance(stored, TodoList)
    assert stored.owner_id == me["id"]
