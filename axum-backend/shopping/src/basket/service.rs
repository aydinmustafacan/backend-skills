use std::sync::Arc;

use app_core::{AppError, Component, RepositoryError, retry::retry_on_conflict, validation};

use super::{
    dto::AddBasketItem,
    model::{Basket, BasketStatus},
    ports::CheckoutListener,
    repository::BasketRepository,
};
use crate::items::service::ItemService;

#[derive(Component)]
pub struct BasketService {
    repository: Arc<dyn BasketRepository>,
    // Same module, different subdomain: a direct dependency on the catalog is fine.
    catalog: Arc<ItemService>,
    checkout_listener: Arc<dyn CheckoutListener>,
}

impl BasketService {
    /// The owner's open basket, created on first use.
    pub async fn open_basket(&self, owner_id: &str) -> Result<Basket, AppError> {
        let owner_id = validation::text("owner_id", owner_id, 64)?;
        if let Some(basket) = self.repository.find_open(&owner_id).await? {
            return Ok(basket);
        }
        match self.repository.insert(Basket::open(owner_id.clone())).await {
            // A concurrent request opened it first.
            Err(RepositoryError::Duplicate) => self
                .repository
                .find_open(&owner_id)
                .await?
                .ok_or(AppError::ConcurrentModification),
            result => Ok(result?),
        }
    }

    pub async fn add_item(
        &self,
        owner_id: &str,
        payload: AddBasketItem,
    ) -> Result<Basket, AppError> {
        let name = validation::text("name", &payload.name, 120)?;
        if payload.quantity == 0 {
            return Err(AppError::BadRequest(
                "quantity must be at least 1".to_owned(),
            ));
        }
        let unit_price_cents = match payload.unit_price_cents {
            Some(price) => price,
            None => self.catalog.price_of(&name).await?.unwrap_or(0),
        };
        let (name, quantity) = (&name, payload.quantity);
        retry_on_conflict(|| async move {
            let mut basket = self.open_basket(owner_id).await?;
            basket.add(name, quantity, unit_price_cents)?;
            Ok(self.repository.update(basket).await?)
        })
        .await
    }

    pub async fn remove_item(&self, owner_id: &str, name: &str) -> Result<Basket, AppError> {
        retry_on_conflict(|| async move {
            let mut basket = self.open_basket(owner_id).await?;
            if !basket.remove(name) {
                return Err(AppError::NotFound("basket item"));
            }
            Ok(self.repository.update(basket).await?)
        })
        .await
    }

    /// Checks out the open basket, then tells the checkout listener. The two are not one transaction:
    /// if the listener fails, the order stays checked out and the error is returned.
    pub async fn checkout(&self, owner_id: &str) -> Result<Basket, AppError> {
        let basket = retry_on_conflict(|| async move {
            let mut basket = self.open_basket(owner_id).await?;
            if basket.items.is_empty() {
                return Err(AppError::BadRequest(
                    "cannot check out an empty basket".to_owned(),
                ));
            }
            basket.status = BasketStatus::CheckedOut;
            Ok(self.repository.update(basket).await?)
        })
        .await?;
        self.checkout_listener.basket_checked_out(&basket).await?;
        Ok(basket)
    }

    pub async fn orders(&self, owner_id: &str) -> Result<Vec<Basket>, AppError> {
        let owner_id = validation::text("owner_id", owner_id, 64)?;
        Ok(self.repository.find_checked_out(&owner_id).await?)
    }
}
