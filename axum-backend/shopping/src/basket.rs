//! Each owner's open basket, and their checked-out orders. Checking out notifies the
//! [`ports::CheckoutListener`] port.

pub mod controller;
pub mod dto;
pub mod model;
pub mod ports;
pub mod repository;
pub mod service;

use app_core::{Container, ContainerBuilder, DiError};
use axum::Router;

use self::{
    controller::BasketController,
    ports::{CheckoutListener, NoCheckoutListener},
    repository::{BasketRepository, in_memory::InMemoryBasketRepository},
    service::BasketService,
};

pub fn configure(container: &mut ContainerBuilder) {
    container
        .bind::<dyn BasketRepository, InMemoryBasketRepository>()
        .component::<BasketService>()
        .component::<BasketController>()
        // Default: shopping works on its own. `general` replaces it with an adapter to todos.
        .bind::<dyn CheckoutListener, NoCheckoutListener>();
}

pub fn routes(container: &Container) -> Result<Router, DiError> {
    container.router::<BasketController>()
}
