from fastapi.testclient import TestClient

from tests.conftest import admin, sign_up


def test_anyone_browses_the_catalog_but_only_admins_change_it(client: TestClient) -> None:
    created = client.post(
        "/api/shopping/items", json={"name": "Oat  Milk", "unit_price_cents": 189}, headers=admin(client)
    )
    by_user = client.post(
        "/api/shopping/items", json={"name": "Tea", "unit_price_cents": 325}, headers=sign_up(client)
    )

    assert created.status_code == 201
    assert by_user.status_code == 403
    catalog = client.get("/api/shopping/items").json()
    assert [(item["name"], item["unit_price_cents"]) for item in catalog] == [("oat milk", 189)]


def test_a_catalog_name_is_unique_ignoring_case(client: TestClient) -> None:
    headers = admin(client)
    client.post("/api/shopping/items", json={"name": "Tea", "unit_price_cents": 325}, headers=headers)

    response = client.post(
        "/api/shopping/items", json={"name": " TEA ", "unit_price_cents": 1}, headers=headers
    )

    assert response.status_code == 409


def test_a_basket_uses_catalog_prices_and_becomes_an_order(client: TestClient) -> None:
    client.post(
        "/api/shopping/items", json={"name": "Coffee", "unit_price_cents": 750}, headers=admin(client)
    )
    headers = sign_up(client)

    client.post("/api/shopping/basket/items", json={"name": "coffee", "quantity": 2}, headers=headers)
    client.post(
        "/api/shopping/basket/items",
        json={"name": "Biscuits", "unit_price_cents": 199},
        headers=headers,
    )
    order = client.post("/api/shopping/basket/checkout", headers=headers).json()

    assert order["status"] == "checked_out"
    assert order["total_cents"] == 2 * 750 + 199
    assert client.get("/api/shopping/basket/orders", headers=headers).json() == [order]
    assert client.get("/api/shopping/basket", headers=headers).json()["items"] == []


def test_baskets_belong_to_their_owner(client: TestClient) -> None:
    owner = sign_up(client)
    client.post("/api/shopping/basket/items", json={"name": "Tea"}, headers=owner)

    other = client.get("/api/shopping/basket", headers=sign_up(client)).json()

    assert other["items"] == []


def test_an_empty_basket_cannot_be_checked_out(client: TestClient) -> None:
    response = client.post("/api/shopping/basket/checkout", headers=sign_up(client))

    assert response.status_code == 400


def test_removing_an_item_that_is_not_in_the_basket_is_404(client: TestClient) -> None:
    response = client.delete("/api/shopping/basket/items/tea", headers=sign_up(client))

    assert response.status_code == 404
