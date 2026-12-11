use std::sync::Arc;

use uuid::Uuid;

use crate::error::AppError;
use crate::features::todos::description::service::DescriptionService;

use super::{
    entity::TodoList,
    payload::{CreateTodoList, UpdateTodoList},
    repository::TodoListRepository,
};

#[derive(Clone)]
pub struct TodoListService {
    repository: Arc<dyn TodoListRepository>,
    description_service: Arc<DescriptionService>,
}

impl TodoListService {
    pub fn new(
        repository: Arc<dyn TodoListRepository>,
        description_service: Arc<DescriptionService>,
    ) -> Self {
        Self {
            repository,
            description_service,
        }
    }

    pub async fn list(&self) -> Result<Vec<TodoList>, AppError> {
        Ok(self.repository.list().await?)
    }

    pub async fn get(&self, id: Uuid) -> Result<TodoList, AppError> {
        self.repository
            .find(id)
            .await?
            .ok_or(AppError::NotFound("todo list"))
    }

    pub async fn create(&self, payload: CreateTodoList) -> Result<TodoList, AppError> {
        let list = TodoList {
            id: Uuid::new_v4(),
            name: validate_name(payload.name)?,
            description: self.description_service.process(payload.description)?,
        };
        Ok(self.repository.save(list).await?)
    }

    pub async fn update(&self, id: Uuid, payload: UpdateTodoList) -> Result<TodoList, AppError> {
        self.repository
            .update(
                id,
                validate_name(payload.name)?,
                self.description_service.process(payload.description)?,
            )
            .await?
            .ok_or(AppError::NotFound("todo list"))
    }
}

fn validate_name(name: String) -> Result<String, AppError> {
    let name = name.trim();
    if name.is_empty() || name.chars().count() > 120 {
        return Err(AppError::BadRequest(
            "name must contain 1 to 120 characters".to_owned(),
        ));
    }
    Ok(name.to_owned())
}
