"""End-to-end through URLs, controllers, services and repositories.

Usernames are unique per test, so this file also passes under
REPOSITORY_BACKEND=memory, where state outlives a single test.
"""

from uuid import uuid4

import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

AUTH = "/api/v1/auth"
LISTS = "/api/v1/lists/"


def signed_in_client() -> APIClient:
    client = APIClient()
    credentials = {"username": f"user-{uuid4().hex[:10]}", "password": "s3cret-pass"}
    assert client.post(f"{AUTH}/register/", credentials, format="json").status_code == 201
    token = client.post(f"{AUTH}/login/", credentials, format="json").data["access_token"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def alice():
    return signed_in_client()


@pytest.fixture
def bob():
    return signed_in_client()


def make_list(client, title="Groceries"):
    return client.post(LISTS, {"title": title}, format="json").data


def make_item(client, list_id, title="Milk"):
    return client.post(f"{LISTS}{list_id}/items/", {"title": title}, format="json").data


def test_register_never_exposes_the_password():
    client = APIClient()
    username = f"user-{uuid4().hex[:10]}"
    response = client.post(
        f"{AUTH}/register/", {"username": username, "password": "s3cret-pass"}, format="json"
    )
    assert response.status_code == 201
    assert set(response.data) == {"id", "username", "created_at"}


def test_duplicate_username_is_a_409():
    client = APIClient()
    body = {"username": f"user-{uuid4().hex[:10]}", "password": "s3cret-pass"}
    client.post(f"{AUTH}/register/", body, format="json")
    response = client.post(f"{AUTH}/register/", body, format="json")
    assert response.status_code == 409
    assert response.data["error"]["code"] == "username_taken"


def test_wrong_password_is_a_401():
    response = APIClient().post(
        f"{AUTH}/login/", {"username": "nobody-here", "password": "wrong-pass"}, format="json"
    )
    assert response.status_code == 401
    assert response.data["error"]["code"] == "invalid_credentials"


def test_me_returns_the_current_user(alice):
    response = alice.get(f"{AUTH}/me/")
    assert response.status_code == 200
    assert response.data["username"].startswith("user-")


@pytest.mark.parametrize(
    "path", [LISTS, f"{LISTS}{uuid4()}/", f"{LISTS}{uuid4()}/items/", f"{AUTH}/me/"]
)
def test_private_routes_require_a_token(path):
    response = APIClient().get(path)
    assert response.status_code == 401
    assert response["WWW-Authenticate"] == "Bearer"


def test_tampered_token_is_rejected(alice):
    alice.credentials(HTTP_AUTHORIZATION="Bearer not.a.real-token")
    response = alice.get(LISTS)
    assert response.status_code == 401
    assert "error" in response.data


def test_list_crud(alice):
    created = make_list(alice)
    url = f"{LISTS}{created['id']}/"

    assert alice.get(LISTS).data == [created]
    assert alice.get(url).data == created

    renamed = alice.patch(url, {"title": "Errands"}, format="json")
    assert renamed.status_code == 200
    assert renamed.data["title"] == "Errands"

    assert alice.delete(url).status_code == 204
    assert alice.get(url).status_code == 404


def test_item_crud(alice):
    todo_list = make_list(alice)
    item = make_item(alice, todo_list["id"])
    items_url = f"{LISTS}{todo_list['id']}/items/"
    url = f"{items_url}{item['id']}/"

    assert item["completed"] is False
    assert alice.get(items_url).data == [item]

    done = alice.patch(url, {"completed": True}, format="json")
    assert done.status_code == 200
    assert done.data["completed"] is True
    assert done.data["title"] == "Milk"

    assert alice.delete(url).status_code == 204
    assert alice.get(items_url).data == []


def test_deleting_a_list_removes_its_items(alice):
    todo_list = make_list(alice)
    item = make_item(alice, todo_list["id"])
    alice.delete(f"{LISTS}{todo_list['id']}/")
    assert alice.get(f"{LISTS}{todo_list['id']}/items/{item['id']}/").status_code == 404


def test_users_only_see_their_own_lists(alice, bob):
    mine = make_list(alice, "Alice's")
    make_list(bob, "Bob's")
    assert [t["id"] for t in alice.get(LISTS).data] == [mine["id"]]


def test_another_users_list_is_a_404_for_every_verb(alice, bob):
    theirs = make_list(bob)
    url = f"{LISTS}{theirs['id']}/"
    assert alice.get(url).status_code == 404
    assert alice.patch(url, {"title": "x"}, format="json").status_code == 404
    assert alice.delete(url).status_code == 404
    assert bob.get(url).data["title"] == theirs["title"]


def test_another_users_items_are_a_404_for_every_verb(alice, bob):
    theirs = make_list(bob)
    item = make_item(bob, theirs["id"])
    items_url = f"{LISTS}{theirs['id']}/items/"
    url = f"{items_url}{item['id']}/"

    assert alice.get(items_url).status_code == 404
    assert alice.post(items_url, {"title": "x"}, format="json").status_code == 404
    assert alice.get(url).status_code == 404
    assert alice.patch(url, {"completed": True}, format="json").status_code == 404
    assert alice.delete(url).status_code == 404
    assert bob.get(url).data == item


def test_another_users_item_is_not_reachable_through_my_list(alice, bob):
    mine = make_list(alice)
    item = make_item(bob, make_list(bob)["id"])
    response = alice.get(f"{LISTS}{mine['id']}/items/{item['id']}/")
    assert response.status_code == 404
    assert response.data["error"]["code"] == "todo_item_not_found"


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({}, "validation_error"),
        ({"title": "   "}, "validation_error"),
        ({"title": "x" * 201}, "validation_error"),
    ],
)
def test_invalid_input_is_a_400_with_the_standard_error_shape(alice, body, code):
    response = alice.post(LISTS, body, format="json")
    assert response.status_code == 400
    assert response.data["error"]["code"] == code


def test_docs_are_public():
    assert APIClient().get("/api/schema/").status_code == 200
    assert APIClient().get("/api/docs/").status_code == 200
