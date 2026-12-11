use std::sync::Arc;

use crate::{
    app_context::AppContext,
    features::todos::{
        description::{clock::SystemClock, service::DescriptionService},
        items::repository::{TodoItemRepository, in_memory::InMemoryTodoItemRepository},
        lists::repository::{TodoListRepository, in_memory::InMemoryTodoListRepository},
    },
};

/// Build the application dependency graph once, before the server starts.
pub fn build_app_context() -> AppContext {
    let list_repository: Arc<dyn TodoListRepository> = Arc::new(InMemoryTodoListRepository::new());
    let item_repository: Arc<dyn TodoItemRepository> = Arc::new(InMemoryTodoItemRepository::new());
    let description_service = Arc::new(DescriptionService::new(Arc::new(SystemClock)));

    AppContext::with_dependencies(list_repository, item_repository, description_service)
}
