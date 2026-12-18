from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import (
    ENVIRONMENT,
    PASSWORD,
    AppFactory,
    FakeClock,
    bearer,
    login,
    sign_up,
    unique_email,
)


def register(client: TestClient, email: str) -> None:
    response = client.post("/api/auth/register", json={"email": email, "password": PASSWORD})
    assert response.status_code == 201, response.text


def test_a_registered_user_logs_in_and_sees_themselves(client: TestClient) -> None:
    email = unique_email()
    register(client, email)

    tokens = login(client, email.upper(), PASSWORD)
    me = client.get("/api/auth/me", headers=bearer(tokens["access_token"]))

    assert me.status_code == 200
    assert me.json()["email"] == email
    assert me.json()["roles"] == []


def test_registering_an_email_twice_is_a_conflict(client: TestClient) -> None:
    email = unique_email()
    register(client, email)

    response = client.post("/api/auth/register", json={"email": email, "password": PASSWORD})

    assert response.status_code == 409


def test_a_short_password_is_rejected(client: TestClient) -> None:
    response = client.post("/api/auth/register", json={"email": unique_email(), "password": "short"})

    assert response.status_code == 422


@pytest.mark.parametrize("email", ["known", "unknown"])
def test_wrong_credentials_get_the_same_401(client: TestClient, email: str) -> None:
    known = unique_email()
    register(client, known)

    response = client.post(
        "/api/auth/login",
        json={"email": known if email == "known" else unique_email(), "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "invalid email or password"}


def test_a_protected_route_without_a_token_is_401(client: TestClient) -> None:
    response = client.get("/api/todos/lists")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_a_forged_token_is_401(client: TestClient) -> None:
    response = client.get("/api/todos/lists", headers=bearer("not.a.jwt"))

    assert response.status_code == 401


def test_an_access_token_expires_after_its_ttl(client: TestClient, clock: FakeClock) -> None:
    headers = sign_up(client)

    clock.advance(timedelta(minutes=15))

    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_a_refresh_token_gives_a_new_pair_once(client: TestClient) -> None:
    email = unique_email()
    register(client, email)
    tokens = login(client, email, PASSWORD)

    refreshed = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    again = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})

    assert refreshed.status_code == 200
    assert client.get("/api/auth/me", headers=bearer(refreshed.json()["access_token"])).status_code == 200
    assert again.status_code == 401


def test_reusing_a_spent_refresh_token_revokes_that_login_only(client: TestClient) -> None:
    email = unique_email()
    register(client, email)
    stolen = login(client, email, PASSWORD)
    other_device = login(client, email, PASSWORD)
    rotated = client.post("/api/auth/refresh", json={"refresh_token": stolen["refresh_token"]}).json()

    client.post("/api/auth/refresh", json={"refresh_token": stolen["refresh_token"]})

    revoked = client.post("/api/auth/refresh", json={"refresh_token": rotated["refresh_token"]})
    unaffected = client.post("/api/auth/refresh", json={"refresh_token": other_device["refresh_token"]})
    assert revoked.status_code == 401
    assert unaffected.status_code == 200


def test_a_refresh_token_expires(client: TestClient, clock: FakeClock) -> None:
    email = unique_email()
    register(client, email)
    tokens = login(client, email, PASSWORD)

    clock.advance(timedelta(days=30))

    response = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 401


def test_logout_revokes_the_refresh_token(client: TestClient) -> None:
    email = unique_email()
    register(client, email)
    tokens = login(client, email, PASSWORD)

    logout = client.post("/api/auth/logout", json={"refresh_token": tokens["refresh_token"]})

    assert logout.status_code == 204
    response = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 401


def test_without_jwt_secret_the_app_boots_and_fails_closed(make_client: AppFactory) -> None:
    client = make_client(environment={})
    email = unique_email()
    register(client, email)

    login_response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    protected = client.get("/api/todos/lists", headers=bearer("anything"))

    assert login_response.status_code == 503
    assert protected.status_code == 503
    assert client.get("/api/shopping/items").status_code == 200


def test_a_jwt_secret_that_is_too_short_stops_the_boot() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET"):
        create_app({**ENVIRONMENT, "JWT_SECRET": "short"})
