pub mod in_memory;

use app_core::RepositoryResult;
use async_trait::async_trait;
use uuid::Uuid;

use super::model::TodoItem;

// Each database adapter implements this contract. The service has no knowledge of SQL, document
// collections, connection pools, or storage-specific errors.
#[async_trait]
pub trait TodoItemRepository: Send + Sync {
    async fn list(&self, list_id: Uuid) -> RepositoryResult<Vec<TodoItem>>;
    async fn find(&self, list_id: Uuid, id: Uuid) -> RepositoryResult<Option<TodoItem>>;
    async fn save(&self, item: TodoItem) -> RepositoryResult<TodoItem>;
    async fn update(
        &self,
        list_id: Uuid,
        id: Uuid,
        title: String,
        description: String,
        completed: bool,
    ) -> RepositoryResult<Option<TodoItem>>;
    async fn delete(&self, list_id: Uuid, id: Uuid) -> RepositoryResult<bool>;
}
