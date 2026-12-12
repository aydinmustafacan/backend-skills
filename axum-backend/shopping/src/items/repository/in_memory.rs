use std::{collections::HashMap, sync::Arc};

use app_core::{Component, RepositoryError, RepositoryResult};
use async_trait::async_trait;
use tokio::sync::RwLock;
use uuid::Uuid;

use super::ItemRepository;
use crate::items::model::Item;

/// Keeps the catalog in a shared map; data disappears when the process stops.
#[derive(Component)]
#[component(provides(dyn ItemRepository))]
pub struct InMemoryItemRepository {
    #[inject(default)]
    store: Arc<RwLock<HashMap<Uuid, Item>>>,
}

#[async_trait]
impl ItemRepository for InMemoryItemRepository {
    async fn list(&self) -> RepositoryResult<Vec<Item>> {
        let mut items: Vec<_> = self.store.read().await.values().cloned().collect();
        items.sort_by(|a, b| a.name.cmp(&b.name));
        Ok(items)
    }

    async fn find(&self, id: Uuid) -> RepositoryResult<Option<Item>> {
        Ok(self.store.read().await.get(&id).cloned())
    }

    async fn find_by_name(&self, name: &str) -> RepositoryResult<Option<Item>> {
        Ok(self
            .store
            .read()
            .await
            .values()
            .find(|item| item.name == name)
            .cloned())
    }

    async fn insert(&self, item: Item) -> RepositoryResult<Item> {
        let mut store = self.store.write().await;
        if store.values().any(|stored| stored.name == item.name) {
            return Err(RepositoryError::Duplicate);
        }
        store.insert(item.id, item.clone());
        Ok(item)
    }

    async fn update_price(
        &self,
        id: Uuid,
        unit_price_cents: u64,
    ) -> RepositoryResult<Option<Item>> {
        let mut store = self.store.write().await;
        let Some(item) = store.get_mut(&id) else {
            return Ok(None);
        };
        item.unit_price_cents = unit_price_cents;
        Ok(Some(item.clone()))
    }

    async fn delete(&self, id: Uuid) -> RepositoryResult<bool> {
        Ok(self.store.write().await.remove(&id).is_some())
    }
}
