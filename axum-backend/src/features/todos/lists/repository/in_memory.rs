use std::{collections::HashMap, sync::Arc};

use async_trait::async_trait;
use tokio::sync::RwLock;
use uuid::Uuid;

use super::TodoListRepository;
use crate::features::todos::{lists::entity::TodoList, repository_error::RepositoryResult};

#[derive(Clone, Default)]
pub struct InMemoryTodoListRepository {
    store: Arc<RwLock<HashMap<Uuid, TodoList>>>,
}

impl InMemoryTodoListRepository {
    pub fn new() -> Self {
        Self::default()
    }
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
}
