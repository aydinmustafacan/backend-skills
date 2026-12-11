use async_trait::async_trait;
use uuid::Uuid;

use super::entity::TodoList;
use crate::features::todos::repository_error::RepositoryResult;

pub mod in_memory;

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
}
