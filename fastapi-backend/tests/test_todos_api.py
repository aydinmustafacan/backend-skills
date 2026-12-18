from typing import Any

from fastapi.testclient import TestClient

from tests.conftest import Headers, sign_up


def create_list(client: TestClient, headers: Headers, name: str = "Groceries") -> dict[str, Any]:
    response = client.post("/api/todos/lists", json={"name": name, "description": "Weekly"}, headers=headers)
    assert response.status_code == 201, response.text
    todo_list: dict[str, Any] = response.json()
    return todo_list


def test_a_list_is_created_with_a_processed_description(client: TestClient) -> None:
    headers = sign_up(client)

    todo_list = create_list(client, headers)

    assert todo_list["description"] == "Weekly\nProcessed at: 2026-01-15T09:30:00+00:00"
    assert client.get("/api/todos/lists", headers=headers).json() == [todo_list]


def test_a_list_is_renamed(client: TestClient) -> None:
    headers = sign_up(client)
    todo_list = create_list(client, headers)

    response = client.put(
        f"/api/todos/lists/{todo_list['id']}",
        json={"name": "  Market  ", "description": "Saturday"},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Market"


def test_another_users_list_is_not_found(client: TestClient) -> None:
    todo_list = create_list(client, sign_up(client))
    stranger = sign_up(client)

    assert client.get(f"/api/todos/lists/{todo_list['id']}", headers=stranger).status_code == 404
    assert client.get("/api/todos/lists", headers=stranger).json() == []
    response = client.post(
        f"/api/todos/lists/{todo_list['id']}/items",
        json={"title": "Milk", "description": "2 l"},
        headers=stranger,
    )
    assert response.status_code == 404


def test_an_item_is_created_completed_and_deleted(client: TestClient) -> None:
    headers = sign_up(client)
    items_url = f"/api/todos/lists/{create_list(client, headers)['id']}/items"

    item = client.post(
        items_url,
        json={"title": "Milk", "description": "2 l", "tags": [" Dairy ", "dairy", ""]},
        headers=headers,
    ).json()
    completed = client.put(
        f"{items_url}/{item['id']}",
        json={"title": "Milk", "description": "2 l", "completed": True},
        headers=headers,
    ).json()
    deleted = client.delete(f"{items_url}/{item['id']}", headers=headers)

    assert item["tags"] == ["dairy"]
    assert completed["completed"] is True
    assert deleted.status_code == 204
    assert client.get(items_url, headers=headers).json() == []


def test_a_blank_title_is_rejected(client: TestClient) -> None:
    headers = sign_up(client)
    items_url = f"/api/todos/lists/{create_list(client, headers)['id']}/items"

    response = client.post(items_url, json={"title": "   ", "description": "x"}, headers=headers)

    assert response.status_code == 422


def test_list_names_are_unique_per_owner(client: TestClient) -> None:
    headers = sign_up(client)
    create_list(client, headers, "Groceries")
    other = create_list(client, headers, "Chores")

    duplicate = client.post(
        "/api/todos/lists", json={"name": "Groceries", "description": "again"}, headers=headers
    )
    renamed = client.put(
        f"/api/todos/lists/{other['id']}", json={"name": "Groceries", "description": "x"}, headers=headers
    )

    assert duplicate.status_code == 409
    assert renamed.status_code == 409
    create_list(client, sign_up(client), "Groceries")  # another owner may use the name
