//! Todo lists. Optionally owned (`owner_id`): an owner's lists connect to their shopping basket.

pub mod controller;
pub mod dto;
pub mod model;
pub mod repository;
pub mod service;

use app_core::{Container, ContainerBuilder, DiError};
use axum::Router;

use self::{
    controller::TodoListController,
    repository::{TodoListRepository, in_memory::InMemoryTodoListRepository},
    service::TodoListService,
};

pub fn configure(container: &mut ContainerBuilder) {
    container
        .bind::<dyn TodoListRepository, InMemoryTodoListRepository>()
        .component::<TodoListService>()
        .component::<TodoListController>();
}

pub fn routes(container: &Container) -> Result<Router, DiError> {
    container.router::<TodoListController>()
}
