use std::{collections::BTreeSet, sync::Arc};

use app_core::{AppError, Component, validation};
use uuid::Uuid;

use super::{
    dto::{CreateTodoItem, UpdateTodoItem},
    model::{SHOPPING_TAG, TodoItem},
    repository::TodoItemRepository,
};
use crate::{
    description::service::DescriptionService,
    lists::{model::TodoList, repository::TodoListRepository},
    ports::ShoppingList,
};

#[derive(Component)]
pub struct TodoItemService {
    item_repository: Arc<dyn TodoItemRepository>,
    // Same module, different subdomain: using the list repository directly is fine.
    list_repository: Arc<dyn TodoListRepository>,
    description_service: Arc<DescriptionService>,
    shopping_list: Arc<dyn ShoppingList>,
}

impl TodoItemService {
    pub async fn list(&self, list_id: Uuid) -> Result<Vec<TodoItem>, AppError> {
        self.find_list(list_id).await?;
        Ok(self.item_repository.list(list_id).await?)
    }

    pub async fn get(&self, list_id: Uuid, id: Uuid) -> Result<TodoItem, AppError> {
        self.find_list(list_id).await?;
        self.item_repository
            .find(list_id, id)
            .await?
            .ok_or(AppError::NotFound("todo item"))
    }

    /// An item tagged `shopping` in an owned list is also put on the owner's shopping list. The two
    /// writes are not one transaction: if the second fails, the item exists and the error is returned.
    pub async fn create(
        &self,
        list_id: Uuid,
        payload: CreateTodoItem,
    ) -> Result<TodoItem, AppError> {
        let list = self.find_list(list_id).await?;
        if payload.quantity == 0 {
            return Err(AppError::BadRequest(
                "quantity must be at least 1".to_owned(),
            ));
        }
        let item = TodoItem {
            id: Uuid::new_v4(),
            list_id,
            title: validation::text("title", &payload.title, 120)?,
            description: self.description_service.process(&payload.description)?,
            completed: false,
            tags: normalise_tags(payload.tags),
        };
        let item = self.item_repository.save(item).await?;
        if let Some(owner_id) = &list.owner_id
            && item.tags.iter().any(|tag| tag == SHOPPING_TAG)
        {
            self.shopping_list
                .add(owner_id, &item.title, payload.quantity)
                .await?;
        }
        Ok(item)
    }

    pub async fn update(
        &self,
        list_id: Uuid,
        id: Uuid,
        payload: UpdateTodoItem,
    ) -> Result<TodoItem, AppError> {
        self.find_list(list_id).await?;
        let title = validation::text("title", &payload.title, 120)?;
        let description = self.description_service.process(&payload.description)?;
        self.item_repository
            .update(list_id, id, title, description, payload.completed)
            .await?
            .ok_or(AppError::NotFound("todo item"))
    }

    pub async fn delete(&self, list_id: Uuid, id: Uuid) -> Result<(), AppError> {
        self.find_list(list_id).await?;
        self.item_repository
            .delete(list_id, id)
            .await?
            .then_some(())
            .ok_or(AppError::NotFound("todo item"))
    }

    async fn find_list(&self, list_id: Uuid) -> Result<TodoList, AppError> {
        self.list_repository
            .find(list_id)
            .await?
            .ok_or(AppError::NotFound("todo list"))
    }
}

fn normalise_tags(tags: Vec<String>) -> Vec<String> {
    tags.iter()
        .map(|tag| tag.trim().to_lowercase())
        .filter(|tag| !tag.is_empty())
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect()
}
