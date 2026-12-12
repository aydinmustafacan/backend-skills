use std::{collections::HashMap, sync::Arc};

use app_core::{Component, RepositoryError, RepositoryResult};
use async_trait::async_trait;
use tokio::sync::RwLock;
use uuid::Uuid;

use super::BasketRepository;
use crate::basket::model::{Basket, BasketStatus};

/// Keeps baskets in a shared map; data disappears when the process stops.
#[derive(Component)]
#[component(provides(dyn BasketRepository))]
pub struct InMemoryBasketRepository {
    #[inject(default)]
    store: Arc<RwLock<HashMap<Uuid, Basket>>>,
}

#[async_trait]
impl BasketRepository for InMemoryBasketRepository {
    async fn find_open(&self, owner_id: &str) -> RepositoryResult<Option<Basket>> {
        Ok(self
            .store
            .read()
            .await
            .values()
            .find(|basket| basket.owner_id == owner_id && basket.status == BasketStatus::Open)
            .cloned())
    }

    async fn insert(&self, basket: Basket) -> RepositoryResult<Basket> {
        let mut store = self.store.write().await;
        let owner_has_open_basket = store.values().any(|stored| {
            stored.owner_id == basket.owner_id && stored.status == BasketStatus::Open
        });
        if basket.status == BasketStatus::Open && owner_has_open_basket {
            return Err(RepositoryError::Duplicate);
        }
        store.insert(basket.id, basket.clone());
        Ok(basket)
    }

    async fn update(&self, mut basket: Basket) -> RepositoryResult<Basket> {
        let mut store = self.store.write().await;
        match store.get(&basket.id) {
            Some(stored) if stored.version == basket.version => {
                basket.version += 1;
                store.insert(basket.id, basket.clone());
                Ok(basket)
            }
            _ => Err(RepositoryError::VersionConflict),
        }
    }

    async fn find_checked_out(&self, owner_id: &str) -> RepositoryResult<Vec<Basket>> {
        let mut orders: Vec<_> = self
            .store
            .read()
            .await
            .values()
            .filter(|basket| {
                basket.owner_id == owner_id && basket.status == BasketStatus::CheckedOut
            })
            .cloned()
            .collect();
        orders.sort_by_key(|basket| basket.id);
        Ok(orders)
    }
}
