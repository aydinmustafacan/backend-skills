//! todos and shopping, connected through their ports by the general module.
mod common;

use app_core::{CoreModule, Module};
use axum::{Router, http::StatusCode};
use common::{application, get, modules_with, post};
use serde_json::{Value, json};
use shopping::ShoppingModule;
use todos::TodosModule;

async fn owned_list(app: &Router, owner_id: &str) -> String {
    let (_, list) = post(
        app,
        "/api/todos/lists",
        json!({"name":"Groceries", "description":"Weekly", "owner_id": owner_id}),
    )
    .await;
    format!("/api/todos/lists/{}/items", list["id"].as_str().unwrap())
}

async fn inbox_items(app: &Router, owner_id: &str) -> Vec<Value> {
    let (_, lists) = get(app, "/api/todos/lists").await;
    let Some(inbox) = lists
        .as_array()
        .unwrap()
        .iter()
        .find(|list| list["owner_id"] == owner_id && list["name"] == "Inbox")
    else {
        return Vec::new();
    };
    let uri = format!("/api/todos/lists/{}/items", inbox["id"].as_str().unwrap());
    get(app, &uri).await.1.as_array().unwrap().clone()
}

#[tokio::test]
async fn a_shopping_todo_puts_its_item_in_the_owners_basket_at_the_catalog_price() {
    let app = application();
    post(
        &app,
        "/api/shopping/items",
        json!({"name":"Milk", "unit_price_cents":120}),
    )
    .await;
    let items = owned_list(&app, "ada").await;

    let (status, _) = post(
        &app,
        &items,
        json!({"title":"Milk", "description":"Semi-skimmed", "tags":["Shopping"], "quantity":2}),
    )
    .await;

    assert_eq!(status, StatusCode::CREATED);
    let (_, basket) = get(&app, "/api/shopping/baskets/ada").await;
    assert_eq!(
        basket["items"],
        json!([{"name":"milk", "quantity":2, "unit_price_cents":120}])
    );
}

#[tokio::test]
async fn a_todo_without_the_shopping_tag_leaves_the_basket_alone() {
    let app = application();
    let items = owned_list(&app, "ada").await;

    post(
        &app,
        &items,
        json!({"title":"Milk", "description":"Call the farm", "tags":["calls"]}),
    )
    .await;

    let (_, basket) = get(&app, "/api/shopping/baskets/ada").await;
    assert_eq!(basket["items"], json!([]));
}

#[tokio::test]
async fn a_checkout_puts_a_pick_up_todo_in_the_owners_inbox() {
    let app = application();
    post(
        &app,
        "/api/shopping/baskets/ada/items",
        json!({"name":"Tea", "quantity":3, "unit_price_cents":325}),
    )
    .await;

    let (_, order) = post(&app, "/api/shopping/baskets/ada/checkout", json!({})).await;

    let todos = inbox_items(&app, "ada").await;
    assert_eq!(todos.len(), 1);
    assert_eq!(
        todos[0]["title"],
        format!("Pick up order {}", order["id"].as_str().unwrap())
    );
    assert!(
        todos[0]["description"]
            .as_str()
            .unwrap()
            .starts_with("3 items, total 9.75\n")
    );
}

#[tokio::test]
async fn checkouts_of_one_owner_share_one_inbox() {
    let app = application();
    for _ in 0..2 {
        post(
            &app,
            "/api/shopping/baskets/ada/items",
            json!({"name":"Tea"}),
        )
        .await;
        post(&app, "/api/shopping/baskets/ada/checkout", json!({})).await;
    }

    let todos = inbox_items(&app, "ada").await;

    assert_eq!(todos.len(), 2);
}

#[tokio::test]
async fn without_general_a_shopping_todo_is_only_a_todo() {
    let modules: [&dyn Module; 3] = [&CoreModule, &TodosModule, &ShoppingModule];
    let app = modules_with(&modules, |_| {});
    let items = owned_list(&app, "ada").await;

    let (status, _) = post(
        &app,
        &items,
        json!({"title":"Milk", "description":"2 l", "tags":["shopping"]}),
    )
    .await;

    assert_eq!(status, StatusCode::CREATED);
    let (_, basket) = get(&app, "/api/shopping/baskets/ada").await;
    assert_eq!(basket["items"], json!([]));
}

#[tokio::test]
async fn todos_runs_without_the_shopping_module() {
    let modules: [&dyn Module; 2] = [&CoreModule, &TodosModule];
    let app = modules_with(&modules, |_| {});
    let items = owned_list(&app, "ada").await;

    let (status, _) = post(
        &app,
        &items,
        json!({"title":"Milk", "description":"2 l", "tags":["shopping"]}),
    )
    .await;

    assert_eq!(status, StatusCode::CREATED);
    assert_eq!(
        get(&app, "/api/shopping/baskets/ada").await.0,
        StatusCode::NOT_FOUND
    );
}

#[tokio::test]
async fn shopping_runs_without_the_todos_module() {
    let modules: [&dyn Module; 2] = [&CoreModule, &ShoppingModule];
    let app = modules_with(&modules, |_| {});
    post(
        &app,
        "/api/shopping/baskets/ada/items",
        json!({"name":"Tea"}),
    )
    .await;

    let (status, _) = post(&app, "/api/shopping/baskets/ada/checkout", json!({})).await;

    assert_eq!(status, StatusCode::OK);
}
