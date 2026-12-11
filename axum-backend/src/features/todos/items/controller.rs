use axum::{
    Json, Router,
    extract::{Path, State},
    http::StatusCode,
    routing::get,
};
use uuid::Uuid;

use crate::{app_context::AppContext, error::AppError};

use super::{
    entity::TodoItem,
    payload::{CreateTodoItem, UpdateTodoItem},
};

pub fn router() -> Router<AppContext> {
    Router::new()
        .route("/lists/{list_id}/items", get(list).post(create))
        .route(
            "/lists/{list_id}/items/{id}",
            get(get_one).put(update).delete(delete),
        )
}

async fn list(
    State(context): State<AppContext>,
    Path(list_id): Path<Uuid>,
) -> Result<Json<Vec<TodoItem>>, AppError> {
    Ok(Json(context.todo_item_service.list(list_id).await?))
}

async fn get_one(
    State(context): State<AppContext>,
    Path((list_id, id)): Path<(Uuid, Uuid)>,
) -> Result<Json<TodoItem>, AppError> {
    Ok(Json(context.todo_item_service.get(list_id, id).await?))
}

async fn create(
    State(context): State<AppContext>,
    Path(list_id): Path<Uuid>,
    Json(payload): Json<CreateTodoItem>,
) -> Result<(StatusCode, Json<TodoItem>), AppError> {
    Ok((
        StatusCode::CREATED,
        Json(context.todo_item_service.create(list_id, payload).await?),
    ))
}

async fn update(
    State(context): State<AppContext>,
    Path((list_id, id)): Path<(Uuid, Uuid)>,
    Json(payload): Json<UpdateTodoItem>,
) -> Result<Json<TodoItem>, AppError> {
    Ok(Json(
        context
            .todo_item_service
            .update(list_id, id, payload)
            .await?,
    ))
}

async fn delete(
    State(context): State<AppContext>,
    Path((list_id, id)): Path<(Uuid, Uuid)>,
) -> Result<StatusCode, AppError> {
    context.todo_item_service.delete(list_id, id).await?;
    Ok(StatusCode::NO_CONTENT)
}
