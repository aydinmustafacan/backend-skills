pub mod in_memory;

use app_core::RepositoryResult;
use async_trait::async_trait;

use super::model::Basket;

#[async_trait]
pub trait BasketRepository: Send + Sync {
    async fn find_open(&self, owner_id: &str) -> RepositoryResult<Option<Basket>>;
    /// Stores a new basket. `RepositoryError::Duplicate` when the owner already has an open basket
    /// (in a database: a unique index on owner_id, partial on status = open).
    async fn insert(&self, basket: Basket) -> RepositoryResult<Basket>;
    /// Replaces the stored basket if its version still equals `basket.version`, and returns it with the
    /// next version. `RepositoryError::VersionConflict` when another write got there first.
    async fn update(&self, basket: Basket) -> RepositoryResult<Basket>;
    async fn find_checked_out(&self, owner_id: &str) -> RepositoryResult<Vec<Basket>>;
}
