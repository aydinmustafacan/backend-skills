use std::sync::Arc;

use app_core::{AppError, Component, Controller};
use axum::{
    Json, Router,
    extract::{Path, State},
    http::StatusCode,
    routing::get,
};
use uuid::Uuid;

use super::{
    dto::{CreateTodoItem, UpdateTodoItem},
    model::TodoItem,
    service::TodoItemService,
};

#[derive(Component)]
pub struct TodoItemController {
    service: Arc<TodoItemService>,
}

impl Controller for TodoItemController {
    fn router(self: Arc<Self>) -> Router {
        Router::new()
            .route("/lists/{list_id}/items", get(Self::list).post(Self::create))
            .route(
                "/lists/{list_id}/items/{id}",
                get(Self::get_one).put(Self::update).delete(Self::delete),
            )
            .with_state(self)
    }
}

impl TodoItemController {
    async fn list(
        State(this): State<Arc<Self>>,
        Path(list_id): Path<Uuid>,
    ) -> Result<Json<Vec<TodoItem>>, AppError> {
        Ok(Json(this.service.list(list_id).await?))
    }

    async fn get_one(
        State(this): State<Arc<Self>>,
        Path((list_id, id)): Path<(Uuid, Uuid)>,
    ) -> Result<Json<TodoItem>, AppError> {
        Ok(Json(this.service.get(list_id, id).await?))
    }

    async fn create(
        State(this): State<Arc<Self>>,
        Path(list_id): Path<Uuid>,
        Json(payload): Json<CreateTodoItem>,
    ) -> Result<(StatusCode, Json<TodoItem>), AppError> {
        Ok((
            StatusCode::CREATED,
            Json(this.service.create(list_id, payload).await?),
        ))
    }

    async fn update(
        State(this): State<Arc<Self>>,
        Path((list_id, id)): Path<(Uuid, Uuid)>,
        Json(payload): Json<UpdateTodoItem>,
    ) -> Result<Json<TodoItem>, AppError> {
        Ok(Json(this.service.update(list_id, id, payload).await?))
    }

    async fn delete(
        State(this): State<Arc<Self>>,
        Path((list_id, id)): Path<(Uuid, Uuid)>,
    ) -> Result<StatusCode, AppError> {
        this.service.delete(list_id, id).await?;
        Ok(StatusCode::NO_CONTENT)
    }
}
