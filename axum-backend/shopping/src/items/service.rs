use std::sync::Arc;

use app_core::{AppError, Component, RepositoryError, validation};
use uuid::Uuid;

use super::{
    dto::{CreateItem, RepriceItem},
    model::{Item, normalise_name},
    repository::ItemRepository,
};

#[derive(Component)]
pub struct ItemService {
    repository: Arc<dyn ItemRepository>,
}

impl ItemService {
    pub async fn list(&self) -> Result<Vec<Item>, AppError> {
        Ok(self.repository.list().await?)
    }

    pub async fn get(&self, id: Uuid) -> Result<Item, AppError> {
        self.repository
            .find(id)
            .await?
            .ok_or(AppError::NotFound("item"))
    }

    pub async fn create(&self, payload: CreateItem) -> Result<Item, AppError> {
        let name = normalise_name(&validation::text("name", &payload.name, 120)?);
        let item = Item {
            id: Uuid::new_v4(),
            name: name.clone(),
            unit_price_cents: payload.unit_price_cents,
        };
        match self.repository.insert(item).await {
            Err(RepositoryError::Duplicate) => {
                Err(AppError::Conflict(format!("item '{name}' already exists")))
            }
            result => Ok(result?),
        }
    }

    pub async fn reprice(&self, id: Uuid, payload: RepriceItem) -> Result<Item, AppError> {
        self.repository
            .update_price(id, payload.unit_price_cents)
            .await?
            .ok_or(AppError::NotFound("item"))
    }

    pub async fn remove(&self, id: Uuid) -> Result<(), AppError> {
        self.repository
            .delete(id)
            .await?
            .then_some(())
            .ok_or(AppError::NotFound("item"))
    }

    /// The catalog price of an item, or `None` when the catalog does not know it.
    pub async fn price_of(&self, name: &str) -> Result<Option<u64>, AppError> {
        Ok(self
            .repository
            .find_by_name(&normalise_name(name))
            .await?
            .map(|item| item.unit_price_cents))
    }
}
