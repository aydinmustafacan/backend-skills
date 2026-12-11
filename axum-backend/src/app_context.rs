use std::sync::Arc;

use crate::features::todos::{
    description::service::DescriptionService,
    items::{repository::TodoItemRepository, service::TodoItemService},
    lists::{repository::TodoListRepository, service::TodoListService},
};

#[derive(Clone)]
pub struct AppContext {
    pub todo_list_service: TodoListService,
    pub todo_item_service: TodoItemService,
}

impl AppContext {
    pub fn with_dependencies(
        list_repository: Arc<dyn TodoListRepository>,
        item_repository: Arc<dyn TodoItemRepository>,
        description_service: Arc<DescriptionService>,
    ) -> Self {
        Self {
            todo_list_service: TodoListService::new(
                list_repository.clone(),
                description_service.clone(),
            ),
            todo_item_service: TodoItemService::new(
                item_repository,
                list_repository,
                description_service,
            ),
        }
    }
}
