use std::{collections::HashMap, sync::Arc};

use async_trait::async_trait;
use tokio::sync::RwLock;
use uuid::Uuid;

use super::TodoItemRepository;
use crate::features::todos::items::entity::TodoItem;
use crate::features::todos::repository_error::RepositoryResult;

#[derive(Clone, Default)]
pub struct InMemoryTodoItemRepository {
    store: Arc<RwLock<HashMap<Uuid, TodoItem>>>,
}

impl InMemoryTodoItemRepository {
    pub fn new() -> Self {
        Self::default()
    }
}

#[async_trait]
impl TodoItemRepository for InMemoryTodoItemRepository {
    async fn list(&self, list_id: Uuid) -> RepositoryResult<Vec<TodoItem>> {
        let mut items: Vec<_> = self
            .store
            .read()
            .await
            .values()
            .filter(|item| item.list_id == list_id)
            .cloned()
            .collect();
        items.sort_by_key(|item| item.id);
        Ok(items)
    }

    async fn find(&self, list_id: Uuid, id: Uuid) -> RepositoryResult<Option<TodoItem>> {
        Ok(self
            .store
            .read()
            .await
            .get(&id)
            .filter(|item| item.list_id == list_id)
            .cloned())
    }

    async fn save(&self, item: TodoItem) -> RepositoryResult<TodoItem> {
        self.store.write().await.insert(item.id, item.clone());
        Ok(item)
    }

    async fn update(
        &self,
        list_id: Uuid,
        id: Uuid,
        title: String,
        description: String,
        completed: bool,
    ) -> RepositoryResult<Option<TodoItem>> {
        let mut store = self.store.write().await;
        let Some(item) = store.get_mut(&id).filter(|item| item.list_id == list_id) else {
            return Ok(None);
        };
        item.title = title;
        item.description = description;
        item.completed = completed;
        Ok(Some(item.clone()))
    }

    async fn delete(&self, list_id: Uuid, id: Uuid) -> RepositoryResult<bool> {
        let mut store = self.store.write().await;
        if store.get(&id).is_some_and(|item| item.list_id == list_id) {
            store.remove(&id);
            Ok(true)
        } else {
            Ok(false)
        }
    }
}
