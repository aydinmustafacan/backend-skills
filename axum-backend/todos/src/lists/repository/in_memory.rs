use std::{collections::HashMap, sync::Arc};

use app_core::{Component, RepositoryResult};
use async_trait::async_trait;
use tokio::sync::RwLock;
use uuid::Uuid;

use super::TodoListRepository;
use crate::lists::model::TodoList;

/// Keeps lists in a shared map; data disappears when the process stops.
#[derive(Component)]
#[component(provides(dyn TodoListRepository))]
pub struct InMemoryTodoListRepository {
    #[inject(default)]
    store: Arc<RwLock<HashMap<Uuid, TodoList>>>,
}

#[async_trait]
impl TodoListRepository for InMemoryTodoListRepository {
    async fn list(&self) -> RepositoryResult<Vec<TodoList>> {
        let mut lists: Vec<_> = self.store.read().await.values().cloned().collect();
        lists.sort_by_key(|list| list.id);
        Ok(lists)
    }

    async fn find(&self, id: Uuid) -> RepositoryResult<Option<TodoList>> {
        Ok(self.store.read().await.get(&id).cloned())
    }

    async fn save(&self, list: TodoList) -> RepositoryResult<TodoList> {
        self.store.write().await.insert(list.id, list.clone());
        Ok(list)
    }

    async fn update(
        &self,
        id: Uuid,
        name: String,
        description: String,
    ) -> RepositoryResult<Option<TodoList>> {
        let mut store = self.store.write().await;
        let Some(list) = store.get_mut(&id) else {
            return Ok(None);
        };
        list.name = name;
        list.description = description;
        Ok(Some(list.clone()))
    }

    async fn find_or_save_by_owner_and_name(&self, list: TodoList) -> RepositoryResult<TodoList> {
        let mut store = self.store.write().await;
        let existing = store
            .values()
            .filter(|stored| stored.owner_id == list.owner_id && stored.name == list.name)
            .min_by_key(|stored| stored.id);
        if let Some(existing) = existing {
            return Ok(existing.clone());
        }
        store.insert(list.id, list.clone());
        Ok(list)
    }
}
