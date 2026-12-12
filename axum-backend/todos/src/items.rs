//! Items of a todo list. An item tagged `shopping` in an owned list is also put on the owner's shopping
//! list, through the [`crate::ports::ShoppingList`] port.

pub mod controller;
pub mod dto;
pub mod model;
pub mod repository;
pub mod service;

use app_core::{Container, ContainerBuilder, DiError};
use axum::Router;

use self::{
    controller::TodoItemController,
    repository::{TodoItemRepository, in_memory::InMemoryTodoItemRepository},
    service::TodoItemService,
};

pub fn configure(container: &mut ContainerBuilder) {
    container
        .bind::<dyn TodoItemRepository, InMemoryTodoItemRepository>()
        .component::<TodoItemService>()
        .component::<TodoItemController>();
}

pub fn routes(container: &Container) -> Result<Router, DiError> {
    container.router::<TodoItemController>()
}
