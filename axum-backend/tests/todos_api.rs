use std::sync::Arc;

use async_trait::async_trait;
use axum::{
    body::{Body, to_bytes},
    http::{Request, StatusCode},
};
use axum_structuring::{
    app,
    app_context::AppContext,
    bootstrap,
    features::todos::{
        description::{clock::Clock, service::DescriptionService},
        items::repository::in_memory::InMemoryTodoItemRepository,
        lists::{
            entity::TodoList,
            repository::{TodoListRepository, in_memory::InMemoryTodoListRepository},
        },
        repository_error::{RepositoryError, RepositoryResult},
    },
};
use chrono::{DateTime, TimeZone, Utc};
use serde_json::{Value, json};
use tower::ServiceExt;
use uuid::Uuid;

async fn request(
    app: axum::Router,
    method: &str,
    uri: &str,
    body: Option<Value>,
) -> (StatusCode, Value) {
    let mut builder = Request::builder().method(method).uri(uri);
    let body = match body {
        Some(value) => {
            builder = builder.header("content-type", "application/json");
            Body::from(value.to_string())
        }
        None => Body::empty(),
    };
    let response = app.oneshot(builder.body(body).unwrap()).await.unwrap();
    let status = response.status();
    let bytes = to_bytes(response.into_body(), usize::MAX).await.unwrap();
    let value = if bytes.is_empty() {
        Value::Null
    } else {
        serde_json::from_slice(&bytes).unwrap()
    };
    (status, value)
}

#[tokio::test]
async fn lists_and_items_have_separate_lifecycles() {
    let app = app(bootstrap::build_app_context());
    let (status, list) = request(
        app.clone(),
        "POST",
        "/api/todos/lists",
        Some(json!({"name":"  Groceries  ", "description":"  Weekly shopping  "})),
    )
    .await;
    assert_eq!(status, StatusCode::CREATED);
    assert_eq!(list["name"], "Groceries");
    assert!(
        list["description"]
            .as_str()
            .unwrap()
            .starts_with("Weekly shopping\nProcessed at: ")
    );
    let list_id = list["id"].as_str().unwrap();
    let list_uri = format!("/api/todos/lists/{list_id}");
    let items_uri = format!("{list_uri}/items");

    let (status, updated_list) = request(
        app.clone(),
        "PUT",
        &list_uri,
        Some(json!({"name":"Errands", "description":"Town errands"})),
    )
    .await;
    assert_eq!(status, StatusCode::OK);
    assert_eq!(updated_list["name"], "Errands");
    assert!(
        updated_list["description"]
            .as_str()
            .unwrap()
            .starts_with("Town errands\nProcessed at: ")
    );

    let (status, item) = request(
        app.clone(),
        "POST",
        &items_uri,
        Some(json!({"title":"  Buy milk  ", "description":"  Two cartons  "})),
    )
    .await;
    assert_eq!(status, StatusCode::CREATED);
    assert_eq!(item["list_id"], list_id);
    assert_eq!(item["title"], "Buy milk");
    assert!(
        item["description"]
            .as_str()
            .unwrap()
            .starts_with("Two cartons\nProcessed at: ")
    );
    let item_uri = format!("{items_uri}/{}", item["id"].as_str().unwrap());

    let (status, items) = request(app.clone(), "GET", &items_uri, None).await;
    assert_eq!(status, StatusCode::OK);
    assert_eq!(items, json!([item]));

    let (status, updated_item) = request(
        app.clone(),
        "PUT",
        &item_uri,
        Some(json!({"title":"Buy bread", "description":"Wholegrain", "completed":true})),
    )
    .await;
    assert_eq!(status, StatusCode::OK);
    assert_eq!(updated_item["completed"], true);
    assert!(
        updated_item["description"]
            .as_str()
            .unwrap()
            .starts_with("Wholegrain\nProcessed at: ")
    );

    let (status, _) = request(app.clone(), "DELETE", &item_uri, None).await;
    assert_eq!(status, StatusCode::NO_CONTENT);
    let (status, error) = request(app, "GET", &item_uri, None).await;
    assert_eq!(status, StatusCode::NOT_FOUND);
    assert_eq!(error["error"], "todo item not found");
}

#[tokio::test]
async fn items_are_scoped_to_their_list() {
    let app = app(bootstrap::build_app_context());
    let (_, first) = request(
        app.clone(),
        "POST",
        "/api/todos/lists",
        Some(json!({"name":"First", "description":"First list"})),
    )
    .await;
    let (_, second) = request(
        app.clone(),
        "POST",
        "/api/todos/lists",
        Some(json!({"name":"Second", "description":"Second list"})),
    )
    .await;
    let first_items = format!("/api/todos/lists/{}/items", first["id"].as_str().unwrap());
    let second_items = format!("/api/todos/lists/{}/items", second["id"].as_str().unwrap());
    let (_, item) = request(
        app.clone(),
        "POST",
        &first_items,
        Some(json!({"title":"Task", "description":"First task"})),
    )
    .await;
    let wrong_uri = format!("{second_items}/{}", item["id"].as_str().unwrap());

    let (status, items) = request(app.clone(), "GET", &second_items, None).await;
    assert_eq!(status, StatusCode::OK);
    assert_eq!(items, json!([]));
    let (status, _) = request(app.clone(), "GET", &wrong_uri, None).await;
    assert_eq!(status, StatusCode::NOT_FOUND);
    let (status, _) = request(app.clone(), "DELETE", &wrong_uri, None).await;
    assert_eq!(status, StatusCode::NOT_FOUND);
    let (status, _) = request(
        app,
        "GET",
        &format!("{first_items}/{}", item["id"].as_str().unwrap()),
        None,
    )
    .await;
    assert_eq!(status, StatusCode::OK);
}

#[tokio::test]
async fn validates_lists_and_requires_a_parent_list() {
    let app = app(bootstrap::build_app_context());
    let (status, error) = request(
        app.clone(),
        "POST",
        "/api/todos/lists",
        Some(json!({"name":"  ", "description":"A list"})),
    )
    .await;
    assert_eq!(status, StatusCode::BAD_REQUEST);
    assert_eq!(error["error"], "name must contain 1 to 120 characters");

    let uri = format!("/api/todos/lists/{}/items", Uuid::new_v4());
    let (status, error) = request(
        app,
        "POST",
        &uri,
        Some(json!({"title":"Task", "description":"A task"})),
    )
    .await;
    assert_eq!(status, StatusCode::NOT_FOUND);
    assert_eq!(error["error"], "todo list not found");
}

struct UnavailableListRepository;

#[async_trait]
impl TodoListRepository for UnavailableListRepository {
    async fn list(&self) -> RepositoryResult<Vec<TodoList>> {
        Err(RepositoryError("database unavailable".to_owned()))
    }

    async fn find(&self, _id: Uuid) -> RepositoryResult<Option<TodoList>> {
        Err(RepositoryError("database unavailable".to_owned()))
    }

    async fn save(&self, _list: TodoList) -> RepositoryResult<TodoList> {
        Err(RepositoryError("database unavailable".to_owned()))
    }

    async fn update(
        &self,
        _id: Uuid,
        _name: String,
        _description: String,
    ) -> RepositoryResult<Option<TodoList>> {
        Err(RepositoryError("database unavailable".to_owned()))
    }
}

#[tokio::test]
async fn injected_repository_errors_are_hidden_from_clients() {
    let context = AppContext::with_dependencies(
        Arc::new(UnavailableListRepository),
        Arc::new(InMemoryTodoItemRepository::new()),
        Arc::new(DescriptionService::new(Arc::new(FixedClock))),
    );
    let (status, error) = request(app(context), "GET", "/api/todos/lists", None).await;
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

#[tokio::test]
async fn shared_description_service_processes_lists_and_items() {
    let context = AppContext::with_dependencies(
        Arc::new(InMemoryTodoListRepository::new()),
        Arc::new(InMemoryTodoItemRepository::new()),
        Arc::new(DescriptionService::new(Arc::new(FixedClock))),
    );
    let app = app(context);
    let (_, list) = request(
        app.clone(),
        "POST",
        "/api/todos/lists",
        Some(json!({"name":"Work", "description":"  Projects  "})),
    )
    .await;
    assert_eq!(
        list["description"],
        "Projects\nProcessed at: 2026-10-31T12:00:00Z"
    );

    let uri = format!("/api/todos/lists/{}/items", list["id"].as_str().unwrap());
    let (_, item) = request(
        app.clone(),
        "POST",
        &uri,
        Some(json!({"title":"Plan", "description":"  Prepare plan  "})),
    )
    .await;
    assert_eq!(
        item["description"],
        "Prepare plan\nProcessed at: 2026-10-31T12:00:00Z"
    );

    let (status, error) = request(
        app,
        "POST",
        &uri,
        Some(json!({"title":"Empty", "description":"  "})),
    )
    .await;
    assert_eq!(status, StatusCode::BAD_REQUEST);
    assert_eq!(
        error["error"],
        "description must contain 1 to 2000 characters"
    );
}
