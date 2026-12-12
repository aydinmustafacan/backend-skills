//! The product catalog: item names and their prices.

pub mod controller;
pub mod dto;
pub mod model;
pub mod repository;
pub mod service;

use app_core::{Container, ContainerBuilder, DiError};
use axum::Router;

use self::{
    controller::ItemController,
    repository::{ItemRepository, in_memory::InMemoryItemRepository},
    service::ItemService,
};

pub fn configure(container: &mut ContainerBuilder) {
    container
        .bind::<dyn ItemRepository, InMemoryItemRepository>()
        .component::<ItemService>()
        .component::<ItemController>();
}

pub fn routes(container: &Container) -> Result<Router, DiError> {
    container.router::<ItemController>()
}
