mod common;

use std::sync::Arc;

use app_core::{RepositoryError, RepositoryResult, clock::Clock};
use async_trait::async_trait;
use axum::http::StatusCode;
use chrono::{DateTime, TimeZone, Utc};
use common::{application, application_with, delete, get, post, put};
use serde_json::{Value, json};
use todos::lists::{model::TodoList, repository::TodoListRepository};
use uuid::Uuid;

fn description(value: &Value) -> &str {
    value["description"].as_str().unwrap()
}

#[tokio::test]
async fn lists_and_items_have_separate_lifecycles() {
    let app = application();
    let (status, list) = post(
        &app,
        "/api/todos/lists",
        json!({"name":"  Groceries  ", "description":"  Weekly shopping  "}),
    )
    .await;
    assert_eq!(status, StatusCode::CREATED);
    assert_eq!(list["name"], "Groceries");
    assert!(description(&list).starts_with("Weekly shopping\nProcessed at: "));
    let list_id = list["id"].as_str().unwrap();
    let list_uri = format!("/api/todos/lists/{list_id}");
    let items_uri = format!("{list_uri}/items");

    let (status, updated_list) = put(
        &app,
        &list_uri,
        json!({"name":"Errands", "description":"Town errands"}),
    )
    .await;
    assert_eq!(status, StatusCode::OK);
    assert_eq!(updated_list["name"], "Errands");
    assert!(description(&updated_list).starts_with("Town errands\nProcessed at: "));

    let (status, item) = post(
        &app,
        &items_uri,
        json!({"title":"  Buy milk  ", "description":"  Two cartons  "}),
    )
    .await;
    assert_eq!(status, StatusCode::CREATED);
    assert_eq!(item["list_id"], list_id);
    assert_eq!(item["title"], "Buy milk");
    assert!(description(&item).starts_with("Two cartons\nProcessed at: "));
    let item_uri = format!("{items_uri}/{}", item["id"].as_str().unwrap());

    let (status, items) = get(&app, &items_uri).await;
    assert_eq!(status, StatusCode::OK);
    assert_eq!(items, json!([item]));

    let (status, updated_item) = put(
        &app,
        &item_uri,
        json!({"title":"Buy bread", "description":"Wholegrain", "completed":true}),
    )
    .await;
    assert_eq!(status, StatusCode::OK);
    assert_eq!(updated_item["completed"], true);
    assert!(description(&updated_item).starts_with("Wholegrain\nProcessed at: "));

    let (status, _) = delete(&app, &item_uri).await;
    assert_eq!(status, StatusCode::NO_CONTENT);
    let (status, error) = get(&app, &item_uri).await;
    assert_eq!(status, StatusCode::NOT_FOUND);
    assert_eq!(error["error"], "todo item not found");
}

#[tokio::test]
async fn items_are_scoped_to_their_list() {
    let app = application();
    let (_, first) = post(
        &app,
        "/api/todos/lists",
        json!({"name":"First", "description":"First list"}),
    )
    .await;
    let (_, second) = post(
        &app,
        "/api/todos/lists",
        json!({"name":"Second", "description":"Second list"}),
    )
    .await;
    let first_items = format!("/api/todos/lists/{}/items", first["id"].as_str().unwrap());
    let second_items = format!("/api/todos/lists/{}/items", second["id"].as_str().unwrap());
    let (_, item) = post(
        &app,
        &first_items,
        json!({"title":"Task", "description":"First task"}),
    )
    .await;
    let item_id = item["id"].as_str().unwrap();
    let wrong_uri = format!("{second_items}/{item_id}");

    let (status, items) = get(&app, &second_items).await;
    assert_eq!(status, StatusCode::OK);
    assert_eq!(items, json!([]));
    let (status, _) = get(&app, &wrong_uri).await;
    assert_eq!(status, StatusCode::NOT_FOUND);
    let (status, _) = delete(&app, &wrong_uri).await;
    assert_eq!(status, StatusCode::NOT_FOUND);
    let (status, _) = get(&app, &format!("{first_items}/{item_id}")).await;
    assert_eq!(status, StatusCode::OK);
}

#[tokio::test]
async fn a_list_name_must_not_be_blank() {
    let app = application();

    let (status, error) = post(
        &app,
        "/api/todos/lists",
        json!({"name":"  ", "description":"A list"}),
    )
    .await;

    assert_eq!(status, StatusCode::BAD_REQUEST);
    assert_eq!(error["error"], "name must contain 1 to 120 characters");
}

#[tokio::test]
async fn an_item_requires_an_existing_list() {
    let app = application();
    let uri = format!("/api/todos/lists/{}/items", Uuid::new_v4());

    let (status, error) = post(&app, &uri, json!({"title":"Task", "description":"A task"})).await;

    assert_eq!(status, StatusCode::NOT_FOUND);
    assert_eq!(error["error"], "todo list not found");
}

#[tokio::test]
async fn item_tags_are_trimmed_lower_cased_and_deduplicated() {
    let app = application();
    let (_, list) = post(
        &app,
        "/api/todos/lists",
        json!({"name":"Home", "description":"Chores"}),
    )
    .await;
    let uri = format!("/api/todos/lists/{}/items", list["id"].as_str().unwrap());

    let (_, item) = post(
        &app,
        &uri,
        json!({"title":"Paint", "description":"Fence", "tags":[" Garden", "garden", "DIY", " "]}),
    )
    .await;

    assert_eq!(item["tags"], json!(["diy", "garden"]));
}

struct UnavailableListRepository;

#[async_trait]
impl TodoListRepository for UnavailableListRepository {
    async fn list(&self) -> RepositoryResult<Vec<TodoList>> {
        Err(RepositoryError::Unavailable(
            "database unavailable".to_owned(),
        ))
    }

    async fn find(&self, _id: Uuid) -> RepositoryResult<Option<TodoList>> {
        Err(RepositoryError::Unavailable(
            "database unavailable".to_owned(),
        ))
    }

    async fn save(&self, _list: TodoList) -> RepositoryResult<TodoList> {
        Err(RepositoryError::Unavailable(
            "database unavailable".to_owned(),
        ))
    }

    async fn update(
        &self,
        _id: Uuid,
        _name: String,
        _description: String,
    ) -> RepositoryResult<Option<TodoList>> {
        Err(RepositoryError::Unavailable(
            "database unavailable".to_owned(),
        ))
    }

    async fn find_or_save_by_owner_and_name(&self, _list: TodoList) -> RepositoryResult<TodoList> {
        Err(RepositoryError::Unavailable(
            "database unavailable".to_owned(),
        ))
    }
}

#[tokio::test]
async fn repository_errors_are_hidden_from_clients() {
    let app = application_with(|container| {
        container.instance::<dyn TodoListRepository>(Arc::new(UnavailableListRepository));
    });

    let (status, error) = get(&app, "/api/todos/lists").await;

    assert_eq!(status, StatusCode::INTERNAL_SERVER_ERROR);
    assert_eq!(error["error"], "internal server error");
}

struct FixedClock;

impl Clock for FixedClock {
    fn now(&self) -> DateTime<Utc> {
        Utc.with_ymd_and_hms(2026, 10, 31, 12, 0, 0)
            .single()
            .unwrap()
    }
}

fn with_fixed_clock() -> axum::Router {
    application_with(|container| {
        container.instance::<dyn Clock>(Arc::new(FixedClock));
    })
}

#[tokio::test]
async fn list_descriptions_are_trimmed_and_stamped() {
    let app = with_fixed_clock();

    let (_, list) = post(
        &app,
        "/api/todos/lists",
        json!({"name":"Work", "description":"  Projects  "}),
    )
    .await;

    assert_eq!(
        list["description"],
        "Projects\nProcessed at: 2026-10-31T12:00:00Z"
    );
}

#[tokio::test]
async fn item_descriptions_are_trimmed_and_stamped() {
    let app = with_fixed_clock();
    let (_, list) = post(
        &app,
        "/api/todos/lists",
        json!({"name":"Work", "description":"Projects"}),
    )
    .await;
    let uri = format!("/api/todos/lists/{}/items", list["id"].as_str().unwrap());

    let (_, item) = post(
        &app,
        &uri,
        json!({"title":"Plan", "description":"  Prepare plan  "}),
    )
    .await;

    assert_eq!(
        item["description"],
        "Prepare plan\nProcessed at: 2026-10-31T12:00:00Z"
    );
}

#[tokio::test]
async fn a_blank_description_is_rejected() {
    let app = application();
    let (_, list) = post(
        &app,
        "/api/todos/lists",
        json!({"name":"Work", "description":"Projects"}),
    )
    .await;
    let uri = format!("/api/todos/lists/{}/items", list["id"].as_str().unwrap());

    let (status, error) = post(&app, &uri, json!({"title":"Empty", "description":"  "})).await;

    assert_eq!(status, StatusCode::BAD_REQUEST);
    assert_eq!(
        error["error"],
        "description must contain 1 to 2000 characters"
    );
}
