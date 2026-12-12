pub mod in_memory;

use app_core::RepositoryResult;
use async_trait::async_trait;
use uuid::Uuid;

use super::model::TodoList;

// Each database adapter implements this contract. The service has no knowledge of SQL, document
// collections, connection pools, or storage-specific errors.
#[async_trait]
pub trait TodoListRepository: Send + Sync {
    async fn list(&self) -> RepositoryResult<Vec<TodoList>>;
    async fn find(&self, id: Uuid) -> RepositoryResult<Option<TodoList>>;
    async fn save(&self, list: TodoList) -> RepositoryResult<TodoList>;
    async fn update(
        &self,
        id: Uuid,
        name: String,
        description: String,
    ) -> RepositoryResult<Option<TodoList>>;
    /// The list with `list`'s owner and name, saving `list` if there is none, as one atomic step.
    async fn find_or_save_by_owner_and_name(&self, list: TodoList) -> RepositoryResult<TodoList>;
}
