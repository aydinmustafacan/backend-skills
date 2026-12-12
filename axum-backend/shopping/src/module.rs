use app_core::{Container, ContainerBuilder, DiError, Module};
use axum::Router;

use crate::{basket, items};

pub struct ShoppingModule;

impl Module for ShoppingModule {
    fn name(&self) -> &'static str {
        "shopping"
    }

    fn configure(&self, container: &mut ContainerBuilder) {
        items::configure(container);
        basket::configure(container);
    }

    fn routes(&self, container: &Container) -> Result<Router, DiError> {
        let routes = items::routes(container)?.merge(basket::routes(container)?);
        Ok(Router::new().nest("/shopping", routes))
    }
}
