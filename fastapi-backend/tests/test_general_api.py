"""The two feature modules connected through general, and each running without the other."""

from typing import Any

from fastapi.testclient import TestClient

from app.core.module import CoreModule
from app.security.module import SecurityModule
from app.shopping.module import ShoppingModule
from app.todos.module import TodosModule
from tests.conftest import AppFactory, Headers, admin, sign_up


def add_shopping_todo(client: TestClient, headers: Headers, title: str, quantity: int) -> None:
    todo_list = client.post(
        "/api/todos/lists", json={"name": "Groceries", "description": "Weekly"}, headers=headers
    ).json()
    response = client.post(
        f"/api/todos/lists/{todo_list['id']}/items",
        json={"title": title, "description": "for breakfast", "tags": ["Shopping"], "quantity": quantity},
        headers=headers,
    )
    assert response.status_code == 201, response.text


def todos_in(client: TestClient, headers: Headers, list_name: str) -> list[dict[str, Any]]:
    lists = client.get("/api/todos/lists", headers=headers).json()
    todo_list = next(item for item in lists if item["name"] == list_name)
    items: list[dict[str, Any]] = client.get(
        f"/api/todos/lists/{todo_list['id']}/items", headers=headers
    ).json()
    return items


def test_a_shopping_todo_lands_in_the_basket_at_the_catalog_price(client: TestClient) -> None:
    client.post("/api/shopping/items", json={"name": "Milk", "unit_price_cents": 120}, headers=admin(client))
    headers = sign_up(client)

    add_shopping_todo(client, headers, "Milk", quantity=2)

    basket = client.get("/api/shopping/basket", headers=headers).json()
    assert basket["items"] == [{"name": "milk", "quantity": 2, "unit_price_cents": 120}]
    assert basket["total_cents"] == 240


def test_a_checkout_creates_a_pick_up_todo_in_the_inbox(client: TestClient) -> None:
    headers = sign_up(client)
    client.post("/api/shopping/basket/items", json={"name": "Tea", "unit_price_cents": 325}, headers=headers)

    order = client.post("/api/shopping/basket/checkout", headers=headers).json()

    [todo] = todos_in(client, headers, "Inbox")
    assert todo["title"] == f"Pick up order {order['id']}"
    assert todo["description"].startswith("1 items, total 3.25\n")
    assert todo["tags"] == ["order"]


def test_todos_runs_without_shopping(make_client: AppFactory) -> None:
    client = make_client(modules=(CoreModule(), SecurityModule(), TodosModule()))
    headers = sign_up(client)

    add_shopping_todo(client, headers, "Milk", quantity=1)

    assert len(todos_in(client, headers, "Groceries")) == 1
    assert client.get("/api/shopping/basket", headers=headers).status_code == 404


def test_shopping_runs_without_todos(make_client: AppFactory) -> None:
    client = make_client(modules=(CoreModule(), SecurityModule(), ShoppingModule()))
    headers = sign_up(client)
    client.post("/api/shopping/basket/items", json={"name": "Tea"}, headers=headers)

    response = client.post("/api/shopping/basket/checkout", headers=headers)

    assert response.status_code == 200
    assert client.get("/api/todos/lists", headers=headers).status_code == 404
