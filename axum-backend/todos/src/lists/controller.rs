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
    dto::{CreateTodoList, UpdateTodoList},
    model::TodoList,
    service::TodoListService,
};

#[derive(Component)]
pub struct TodoListController {
    service: Arc<TodoListService>,
}

impl Controller for TodoListController {
    fn router(self: Arc<Self>) -> Router {
        Router::new()
            .route("/lists", get(Self::list).post(Self::create))
            .route("/lists/{id}", get(Self::get_one).put(Self::update))
            .with_state(self)
    }
}

impl TodoListController {
    async fn list(State(this): State<Arc<Self>>) -> Result<Json<Vec<TodoList>>, AppError> {
        Ok(Json(this.service.list().await?))
    }

    async fn get_one(
        State(this): State<Arc<Self>>,
        Path(id): Path<Uuid>,
    ) -> Result<Json<TodoList>, AppError> {
        Ok(Json(this.service.get(id).await?))
    }

    async fn create(
        State(this): State<Arc<Self>>,
        Json(payload): Json<CreateTodoList>,
    ) -> Result<(StatusCode, Json<TodoList>), AppError> {
        Ok((
            StatusCode::CREATED,
            Json(this.service.create(payload).await?),
        ))
    }

    async fn update(
        State(this): State<Arc<Self>>,
        Path(id): Path<Uuid>,
        Json(payload): Json<UpdateTodoList>,
    ) -> Result<Json<TodoList>, AppError> {
        Ok(Json(this.service.update(id, payload).await?))
    }
}
