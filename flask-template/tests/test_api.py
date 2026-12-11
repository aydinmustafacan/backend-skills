"""End-to-end HTTP tests through the real controller, service and repository stack."""

from __future__ import annotations

from typing import Any

import pytest
from flask.testing import FlaskClient

LISTS = "/api/v1/lists"


def create_list(client: FlaskClient, name: str = "Groceries") -> dict[str, Any]:
    response = client.post(LISTS, json={"name": name})
    assert response.status_code == 201
    body: dict[str, Any] = response.get_json()
    return body


def create_item(client: FlaskClient, list_id: str, title: str = "Milk") -> dict[str, Any]:
    response = client.post(f"{LISTS}/{list_id}/items", json={"title": title})
    assert response.status_code == 201
    body: dict[str, Any] = response.get_json()
    return body


def test_list_crud(client: FlaskClient) -> None:
    response = client.post(LISTS, json={"name": "  Groceries  "})
    created = response.get_json()
    url = f"{LISTS}/{created['id']}"
    assert response.status_code == 201
    assert response.headers["Location"] == url
    assert created["name"] == "Groceries"

    assert client.get(url).get_json() == created

    renamed = client.patch(url, json={"name": "Shopping"}).get_json()
    assert renamed["name"] == "Shopping"
    assert renamed["created_at"] == created["created_at"]
    assert client.get(url).get_json() == renamed

    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


def test_item_crud(client: FlaskClient) -> None:
    list_id = create_list(client)["id"]
    items = f"{LISTS}/{list_id}/items"

    response = client.post(items, json={"title": "Milk", "description": "Semi-skimmed"})
    created = response.get_json()
    url = f"{items}/{created['id']}"
    assert response.status_code == 201
    assert response.headers["Location"] == url
    assert created["list_id"] == list_id
    assert created["completed"] is False

    assert client.get(url).get_json() == created
    assert client.get(items).get_json()["data"] == [created]

    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


def test_patch_changes_only_the_fields_sent(client: FlaskClient) -> None:
    list_id = create_list(client)["id"]
    items = f"{LISTS}/{list_id}/items"
    created = client.post(items, json={"title": "Milk", "description": "Semi-skimmed"}).get_json()
    url = f"{items}/{created['id']}"

    completed = client.patch(url, json={"completed": True}).get_json()
    assert (completed["title"], completed["description"]) == ("Milk", "Semi-skimmed")
    assert completed["completed"] is True

    cleared = client.patch(url, json={"description": None}).get_json()
    assert cleared["description"] is None
    assert cleared["completed"] is True


def test_empty_patch_changes_nothing(client: FlaskClient) -> None:
    created = create_list(client)

    response = client.patch(f"{LISTS}/{created['id']}", json={})

    assert response.get_json() == created


def test_deleting_a_list_deletes_its_items(client: FlaskClient) -> None:
    list_id = create_list(client)["id"]
    create_item(client, list_id)

    assert client.delete(f"{LISTS}/{list_id}").status_code == 204

    assert client.get(f"{LISTS}/{list_id}/items").status_code == 404


def test_pagination(client: FlaskClient) -> None:
    for name in ("a", "b", "c"):
        create_list(client, name)

    body = client.get(f"{LISTS}?limit=2&offset=1").get_json()

    assert len(body["data"]) == 2
    assert (body["limit"], body["offset"]) == (2, 1)


def test_item_is_not_reachable_through_another_of_the_users_lists(client: FlaskClient) -> None:
    owner_id = create_list(client)["id"]
    other_id = create_list(client)["id"]
    item_id = create_item(client, owner_id)["id"]
    foreign_url = f"{LISTS}/{other_id}/items/{item_id}"

    assert client.get(foreign_url).status_code == 404
    assert client.patch(foreign_url, json={"title": "Hacked"}).status_code == 404
    assert client.delete(foreign_url).status_code == 404
    assert client.get(f"{LISTS}/{owner_id}/items/{item_id}").get_json()["title"] == "Milk"


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/missing", None),
        ("patch", "/missing", {"name": "x"}),
        ("delete", "/missing", None),
        ("get", "/missing/items", None),
        ("post", "/missing/items", {"title": "x"}),
        ("get", "/missing/items/missing", None),
    ],
)
def test_missing_resources_return_json_404(
    client: FlaskClient, method: str, path: str, body: dict[str, str] | None
) -> None:
    response = getattr(client, method)(f"{LISTS}{path}", json=body)

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "not_found"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"name": ""},
        {"name": "   "},
        {"name": "x" * 256},
        {"name": 1},
        {"name": None},
        {"name": "ok", "unknown": 1},
        ["not", "an", "object"],
    ],
)
def test_invalid_list_bodies_are_rejected(client: FlaskClient, body: object) -> None:
    response = client.post(LISTS, json=body)

    assert response.status_code == 422
    assert response.get_json()["error"]["code"] == "validation_error"


@pytest.mark.parametrize(
    "body", [{"title": None}, {"title": ""}, {"completed": None}, {"completed": "yes"}]
)
def test_invalid_item_patches_are_rejected(client: FlaskClient, body: dict[str, object]) -> None:
    list_id = create_list(client)["id"]
    item_id = create_item(client, list_id)["id"]

    response = client.patch(f"{LISTS}/{list_id}/items/{item_id}", json=body)

    assert response.status_code == 422


@pytest.mark.parametrize("query", ["limit=0", "limit=201", "limit=abc", "offset=-1"])
def test_invalid_pagination_is_rejected(client: FlaskClient, query: str) -> None:
    assert client.get(f"{LISTS}?{query}").status_code == 422


def test_non_json_body_returns_json_error(client: FlaskClient) -> None:
    response = client.post(LISTS, data="name=x", content_type="text/plain")

    assert response.status_code == 415
    assert response.get_json()["error"]["code"] == "unsupported_media_type"


def test_unknown_route_returns_json_error(anonymous_client: FlaskClient) -> None:
    response = anonymous_client.get("/nope")

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "not_found"
