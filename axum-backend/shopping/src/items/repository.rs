pub mod in_memory;

use app_core::RepositoryResult;
use async_trait::async_trait;
use uuid::Uuid;

use super::model::Item;

#[async_trait]
pub trait ItemRepository: Send + Sync {
    async fn list(&self) -> RepositoryResult<Vec<Item>>;
    async fn find(&self, id: Uuid) -> RepositoryResult<Option<Item>>;
    /// `name` is already normalised.
    async fn find_by_name(&self, name: &str) -> RepositoryResult<Option<Item>>;
    /// `RepositoryError::Duplicate` when an item with the same name exists (a unique index).
    async fn insert(&self, item: Item) -> RepositoryResult<Item>;
    async fn update_price(&self, id: Uuid, unit_price_cents: u64)
    -> RepositoryResult<Option<Item>>;
    async fn delete(&self, id: Uuid) -> RepositoryResult<bool>;
}
