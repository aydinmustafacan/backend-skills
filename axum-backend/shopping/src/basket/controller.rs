use std::sync::Arc;

use app_core::{AppError, Component, Controller};
use axum::{
    Json, Router,
    extract::{Path, State},
    routing::{delete, get, post},
};

use super::{dto::AddBasketItem, model::Basket, service::BasketService};

#[derive(Component)]
pub struct BasketController {
    service: Arc<BasketService>,
}

impl Controller for BasketController {
    fn router(self: Arc<Self>) -> Router {
        Router::new()
            .route("/baskets/{owner_id}", get(Self::open_basket))
            .route("/baskets/{owner_id}/items", post(Self::add_item))
            .route(
                "/baskets/{owner_id}/items/{name}",
                delete(Self::remove_item),
            )
            .route("/baskets/{owner_id}/checkout", post(Self::checkout))
            .route("/baskets/{owner_id}/orders", get(Self::orders))
            .with_state(self)
    }
}

impl BasketController {
    async fn open_basket(
        State(this): State<Arc<Self>>,
        Path(owner_id): Path<String>,
    ) -> Result<Json<Basket>, AppError> {
        Ok(Json(this.service.open_basket(&owner_id).await?))
    }

    async fn add_item(
        State(this): State<Arc<Self>>,
        Path(owner_id): Path<String>,
        Json(payload): Json<AddBasketItem>,
    ) -> Result<Json<Basket>, AppError> {
        Ok(Json(this.service.add_item(&owner_id, payload).await?))
    }

    async fn remove_item(
        State(this): State<Arc<Self>>,
        Path((owner_id, name)): Path<(String, String)>,
    ) -> Result<Json<Basket>, AppError> {
        Ok(Json(this.service.remove_item(&owner_id, &name).await?))
    }

    async fn checkout(
        State(this): State<Arc<Self>>,
        Path(owner_id): Path<String>,
    ) -> Result<Json<Basket>, AppError> {
        Ok(Json(this.service.checkout(&owner_id).await?))
    }

    async fn orders(
        State(this): State<Arc<Self>>,
        Path(owner_id): Path<String>,
    ) -> Result<Json<Vec<Basket>>, AppError> {
        Ok(Json(this.service.orders(&owner_id).await?))
    }
}
