use app_core::{Container, ContainerBuilder, DiError, Module};
use axum::Router;

use crate::{
    description, items, lists,
    ports::{NoShoppingList, ShoppingList},
};

pub struct TodosModule;

impl Module for TodosModule {
    fn name(&self) -> &'static str {
        "todos"
    }

    fn configure(&self, container: &mut ContainerBuilder) {
        description::configure(container);
        lists::configure(container);
        items::configure(container);
        // Default: todos works on its own. `general` replaces it with an adapter to the shopping basket.
        container.bind::<dyn ShoppingList, NoShoppingList>();
    }

    fn routes(&self, container: &Container) -> Result<Router, DiError> {
        let routes = lists::routes(container)?.merge(items::routes(container)?);
        Ok(Router::new().nest("/todos", routes))
    }
}
