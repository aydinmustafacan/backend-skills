use std::sync::Arc;

use uuid::Uuid;

use crate::error::AppError;
use crate::features::todos::description::service::DescriptionService;
use crate::features::todos::lists::repository::TodoListRepository;

use super::{
    entity::TodoItem,
    payload::{CreateTodoItem, UpdateTodoItem},
    repository::TodoItemRepository,
};

#[derive(Clone)]
pub struct TodoItemService {
    item_repository: Arc<dyn TodoItemRepository>,
    list_repository: Arc<dyn TodoListRepository>,
    description_service: Arc<DescriptionService>,
}

impl TodoItemService {
    pub fn new(
        item_repository: Arc<dyn TodoItemRepository>,
        list_repository: Arc<dyn TodoListRepository>,
        description_service: Arc<DescriptionService>,
    ) -> Self {
        Self {
            item_repository,
            list_repository,
            description_service,
        }
    }

    pub async fn list(&self, list_id: Uuid) -> Result<Vec<TodoItem>, AppError> {
        self.ensure_list_exists(list_id).await?;
        Ok(self.item_repository.list(list_id).await?)
    }

    pub async fn get(&self, list_id: Uuid, id: Uuid) -> Result<TodoItem, AppError> {
        self.ensure_list_exists(list_id).await?;
        self.item_repository
            .find(list_id, id)
            .await?
            .ok_or(AppError::NotFound("todo item"))
    }

    pub async fn create(
        &self,
        list_id: Uuid,
        payload: CreateTodoItem,
    ) -> Result<TodoItem, AppError> {
        self.ensure_list_exists(list_id).await?;
        let item = TodoItem {
            id: Uuid::new_v4(),
            list_id,
            title: validate_title(payload.title)?,
            description: self.description_service.process(payload.description)?,
            completed: false,
        };
        Ok(self.item_repository.save(item).await?)
    }

    pub async fn update(
        &self,
        list_id: Uuid,
        id: Uuid,
        payload: UpdateTodoItem,
    ) -> Result<TodoItem, AppError> {
        self.ensure_list_exists(list_id).await?;
        let title = validate_title(payload.title)?;
        let description = self.description_service.process(payload.description)?;
        self.item_repository
            .update(list_id, id, title, description, payload.completed)
            .await?
            .ok_or(AppError::NotFound("todo item"))
    }

    pub async fn delete(&self, list_id: Uuid, id: Uuid) -> Result<(), AppError> {
        self.ensure_list_exists(list_id).await?;
        self.item_repository
            .delete(list_id, id)
            .await?
            .then_some(())
            .ok_or(AppError::NotFound("todo item"))
    }

    async fn ensure_list_exists(&self, list_id: Uuid) -> Result<(), AppError> {
        self.list_repository
            .find(list_id)
            .await?
            .map(|_| ())
            .ok_or(AppError::NotFound("todo list"))
    }
}

fn validate_title(title: String) -> Result<String, AppError> {
    let title = title.trim();
    if title.is_empty() || title.chars().count() > 120 {
        return Err(AppError::BadRequest(
            "title must contain 1 to 120 characters".to_owned(),
        ));
    }
    Ok(title.to_owned())
}
