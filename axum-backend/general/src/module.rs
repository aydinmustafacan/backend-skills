use app_core::{ContainerBuilder, Module};
use shopping::basket::ports::CheckoutListener;
use todos::ports::ShoppingList;

use crate::adapters::{
    basket_shopping_list::BasketShoppingList, todo_checkout_listener::TodoCheckoutListener,
};

/// Must be configured after todos and shopping, so its bindings replace their no-op defaults.
pub struct GeneralModule;

impl Module for GeneralModule {
    fn name(&self) -> &'static str {
        "general"
    }

    fn configure(&self, container: &mut ContainerBuilder) {
        container
            .bind::<dyn ShoppingList, BasketShoppingList>()
            .bind::<dyn CheckoutListener, TodoCheckoutListener>();
    }
}
