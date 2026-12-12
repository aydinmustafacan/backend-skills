mod common;

use axum::http::StatusCode;
use common::{application, delete, get, post, put};
use serde_json::json;

#[tokio::test]
async fn catalog_items_are_created_with_a_normalised_name() {
    let app = application();

    let (status, item) = post(
        &app,
        "/api/shopping/items",
        json!({"name":"  Coffee ", "unit_price_cents":750}),
    )
    .await;

    assert_eq!(status, StatusCode::CREATED);
    assert_eq!(item["name"], "coffee");
}

#[tokio::test]
async fn a_catalog_item_name_can_only_be_used_once() {
    let app = application();
    post(
        &app,
        "/api/shopping/items",
        json!({"name":"Coffee", "unit_price_cents":750}),
    )
    .await;

    let (status, error) = post(
        &app,
        "/api/shopping/items",
        json!({"name":"COFFEE", "unit_price_cents":700}),
    )
    .await;

    assert_eq!(status, StatusCode::CONFLICT);
    assert_eq!(error["error"], "item 'coffee' already exists");
}

#[tokio::test]
async fn a_catalog_item_can_be_repriced() {
    let app = application();
    let (_, item) = post(
        &app,
        "/api/shopping/items",
        json!({"name":"Tea", "unit_price_cents":300}),
    )
    .await;
    let uri = format!("/api/shopping/items/{}", item["id"].as_str().unwrap());

    put(&app, &uri, json!({"unit_price_cents":325})).await;

    let (_, repriced) = get(&app, &uri).await;
    assert_eq!(repriced["unit_price_cents"], 325);
}

#[tokio::test]
async fn a_removed_catalog_item_is_gone() {
    let app = application();
    let (_, item) = post(
        &app,
        "/api/shopping/items",
        json!({"name":"Tea", "unit_price_cents":300}),
    )
    .await;
    let uri = format!("/api/shopping/items/{}", item["id"].as_str().unwrap());

    let (status, _) = delete(&app, &uri).await;

    assert_eq!(status, StatusCode::NO_CONTENT);
    assert_eq!(get(&app, &uri).await.0, StatusCode::NOT_FOUND);
}

#[tokio::test]
async fn a_basket_item_without_a_price_takes_the_catalog_price() {
    let app = application();
    post(
        &app,
        "/api/shopping/items",
        json!({"name":"Coffee", "unit_price_cents":750}),
    )
    .await;

    let (status, basket) = post(
        &app,
        "/api/shopping/baskets/ada/items",
        json!({"name":"coffee", "quantity":2}),
    )
    .await;

    assert_eq!(status, StatusCode::OK);
    assert_eq!(basket["total_cents"], 1_500);
}

#[tokio::test]
async fn a_basket_item_unknown_to_the_catalog_costs_nothing() {
    let app = application();

    let (_, basket) = post(
        &app,
        "/api/shopping/baskets/ada/items",
        json!({"name":"Pebble"}),
    )
    .await;

    assert_eq!(
        basket["items"],
        json!([{"name":"pebble", "quantity":1, "unit_price_cents":0}])
    );
}

#[tokio::test]
async fn a_basket_item_can_be_removed() {
    let app = application();
    post(
        &app,
        "/api/shopping/baskets/ada/items",
        json!({"name":"Tea", "unit_price_cents":325}),
    )
    .await;

    let (status, basket) = delete(&app, "/api/shopping/baskets/ada/items/TEA").await;

    assert_eq!(status, StatusCode::OK);
    assert_eq!(basket["items"], json!([]));
}

#[tokio::test]
async fn baskets_belong_to_their_owner() {
    let app = application();
    post(
        &app,
        "/api/shopping/baskets/ada/items",
        json!({"name":"Tea"}),
    )
    .await;

    let (_, basket) = get(&app, "/api/shopping/baskets/grace").await;

    assert_eq!(basket["items"], json!([]));
}

#[tokio::test]
async fn an_empty_basket_cannot_be_checked_out() {
    let app = application();

    let (status, error) = post(&app, "/api/shopping/baskets/ada/checkout", json!({})).await;

    assert_eq!(status, StatusCode::BAD_REQUEST);
    assert_eq!(error["error"], "cannot check out an empty basket");
}

#[tokio::test]
async fn a_checked_out_basket_becomes_an_order() {
    let app = application();
    post(
        &app,
        "/api/shopping/baskets/ada/items",
        json!({"name":"Tea", "unit_price_cents":325}),
    )
    .await;

    let (_, checked_out) = post(&app, "/api/shopping/baskets/ada/checkout", json!({})).await;

    let (_, orders) = get(&app, "/api/shopping/baskets/ada/orders").await;
    assert_eq!(orders[0]["id"], checked_out["id"]);
    assert_eq!(orders[0]["status"], "checked_out");
}

#[tokio::test]
async fn after_checkout_the_owner_gets_a_new_empty_basket() {
    let app = application();
    post(
        &app,
        "/api/shopping/baskets/ada/items",
        json!({"name":"Tea"}),
    )
    .await;
    let (_, checked_out) = post(&app, "/api/shopping/baskets/ada/checkout", json!({})).await;

    let (_, basket) = get(&app, "/api/shopping/baskets/ada").await;

    assert_ne!(basket["id"], checked_out["id"]);
    assert_eq!(basket["items"], json!([]));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn concurrent_adds_to_one_basket_are_not_lost() {
    let app = application();

    let adds = (0..16).map(|_| {
        let app = app.clone();
        tokio::spawn(async move {
            post(
                &app,
                "/api/shopping/baskets/ada/items",
                json!({"name":"Tea"}),
            )
            .await
            .0
        })
    });
    for add in adds {
        assert_eq!(add.await.unwrap(), StatusCode::OK);
    }

    let (_, basket) = get(&app, "/api/shopping/baskets/ada").await;
    assert_eq!(basket["items"][0]["quantity"], 16);
}
