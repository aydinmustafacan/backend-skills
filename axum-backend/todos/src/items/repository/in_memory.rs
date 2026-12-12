use std::{collections::HashMap, sync::Arc};

use app_core::{Component, RepositoryResult};
use async_trait::async_trait;
use tokio::sync::RwLock;
use uuid::Uuid;

use super::TodoItemRepository;
use crate::items::model::TodoItem;

/// Keeps items in a shared map; data disappears when the process stops.
#[derive(Component)]
#[component(provides(dyn TodoItemRepository))]
pub struct InMemoryTodoItemRepository {
    #[inject(default)]
    store: Arc<RwLock<HashMap<Uuid, TodoItem>>>,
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
