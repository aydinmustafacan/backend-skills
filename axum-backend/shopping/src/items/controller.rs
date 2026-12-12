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
    dto::{CreateItem, RepriceItem},
    model::Item,
    service::ItemService,
};

#[derive(Component)]
pub struct ItemController {
    service: Arc<ItemService>,
}

impl Controller for ItemController {
    fn router(self: Arc<Self>) -> Router {
        Router::new()
            .route("/items", get(Self::list).post(Self::create))
            .route(
                "/items/{id}",
                get(Self::get_one).put(Self::reprice).delete(Self::remove),
            )
            .with_state(self)
    }
}

impl ItemController {
    async fn list(State(this): State<Arc<Self>>) -> Result<Json<Vec<Item>>, AppError> {
        Ok(Json(this.service.list().await?))
    }

    async fn get_one(
        State(this): State<Arc<Self>>,
        Path(id): Path<Uuid>,
    ) -> Result<Json<Item>, AppError> {
        Ok(Json(this.service.get(id).await?))
    }

    async fn create(
        State(this): State<Arc<Self>>,
        Json(payload): Json<CreateItem>,
    ) -> Result<(StatusCode, Json<Item>), AppError> {
        Ok((
            StatusCode::CREATED,
            Json(this.service.create(payload).await?),
        ))
    }

    async fn reprice(
        State(this): State<Arc<Self>>,
        Path(id): Path<Uuid>,
        Json(payload): Json<RepriceItem>,
    ) -> Result<Json<Item>, AppError> {
        Ok(Json(this.service.reprice(id, payload).await?))
    }

    async fn remove(
        State(this): State<Arc<Self>>,
        Path(id): Path<Uuid>,
    ) -> Result<StatusCode, AppError> {
        this.service.remove(id).await?;
        Ok(StatusCode::NO_CONTENT)
    }
}
