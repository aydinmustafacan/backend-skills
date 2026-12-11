use axum::{
    Json, Router,
    extract::{Path, State},
    http::StatusCode,
    routing::get,
};
use uuid::Uuid;

use crate::{app_context::AppContext, error::AppError};

use super::{
    entity::TodoList,
    payload::{CreateTodoList, UpdateTodoList},
};

pub fn router() -> Router<AppContext> {
    Router::new()
        .route("/lists", get(list).post(create))
        .route("/lists/{id}", get(get_one).put(update))
}

async fn list(State(context): State<AppContext>) -> Result<Json<Vec<TodoList>>, AppError> {
    Ok(Json(context.todo_list_service.list().await?))
}

async fn get_one(
    State(context): State<AppContext>,
    Path(id): Path<Uuid>,
) -> Result<Json<TodoList>, AppError> {
    Ok(Json(context.todo_list_service.get(id).await?))
}

async fn create(
    State(context): State<AppContext>,
    Json(payload): Json<CreateTodoList>,
) -> Result<(StatusCode, Json<TodoList>), AppError> {
    Ok((
        StatusCode::CREATED,
        Json(context.todo_list_service.create(payload).await?),
    ))
}

async fn update(
    State(context): State<AppContext>,
    Path(id): Path<Uuid>,
    Json(payload): Json<UpdateTodoList>,
) -> Result<Json<TodoList>, AppError> {
    Ok(Json(context.todo_list_service.update(id, payload).await?))
}
