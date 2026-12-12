use std::sync::Arc;

use app_core::{AppError, Component, validation};
use uuid::Uuid;

use super::{
    dto::{CreateTodoList, UpdateTodoList},
    model::TodoList,
    repository::TodoListRepository,
};
use crate::description::service::DescriptionService;

const INBOX: &str = "Inbox";

#[derive(Component)]
pub struct TodoListService {
    repository: Arc<dyn TodoListRepository>,
    description_service: Arc<DescriptionService>,
}

impl TodoListService {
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
            owner_id: payload
                .owner_id
                .as_deref()
                .map(validate_owner)
                .transpose()?,
            name: validation::text("name", &payload.name, 120)?,
            description: self.description_service.process(&payload.description)?,
        };
        Ok(self.repository.save(list).await?)
    }

    pub async fn update(&self, id: Uuid, payload: UpdateTodoList) -> Result<TodoList, AppError> {
        self.repository
            .update(
                id,
                validation::text("name", &payload.name, 120)?,
                self.description_service.process(&payload.description)?,
            )
            .await?
            .ok_or(AppError::NotFound("todo list"))
    }

    /// The owner's "Inbox" list, created on first use: where todos made by other modules go.
    pub async fn inbox(&self, owner_id: &str) -> Result<TodoList, AppError> {
        let inbox = TodoList {
            id: Uuid::new_v4(),
            owner_id: Some(validate_owner(owner_id)?),
            name: INBOX.to_owned(),
            description: self
                .description_service
                .process("Todos created for you by other parts of the app")?,
        };
        Ok(self
            .repository
            .find_or_save_by_owner_and_name(inbox)
            .await?)
    }
}

fn validate_owner(owner_id: &str) -> Result<String, AppError> {
    validation::text("owner_id", owner_id, 64)
}
