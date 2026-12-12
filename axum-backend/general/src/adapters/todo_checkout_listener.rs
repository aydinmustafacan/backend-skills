use std::sync::Arc;

use app_core::{AppError, Component};
use async_trait::async_trait;
use shopping::basket::{model::Basket, ports::CheckoutListener};
use todos::{
    items::{dto::CreateTodoItem, service::TodoItemService},
    lists::service::TodoListService,
};

/// shopping's `CheckoutListener` port -> todos: a checkout puts a "Pick up order" todo in the owner's
/// Inbox list.
#[derive(Component)]
#[component(provides(dyn CheckoutListener))]
pub struct TodoCheckoutListener {
    lists: Arc<TodoListService>,
    items: Arc<TodoItemService>,
}

#[async_trait]
impl CheckoutListener for TodoCheckoutListener {
    async fn basket_checked_out(&self, basket: &Basket) -> Result<(), AppError> {
        let inbox = self.lists.inbox(&basket.owner_id).await?;
        let todo = CreateTodoItem {
            title: format!("Pick up order {}", basket.id),
            description: format!(
                "{} items, total {}.{:02}",
                basket.item_count(),
                basket.total_cents / 100,
                basket.total_cents % 100
            ),
            tags: vec!["order".to_owned()],
            quantity: 1,
        };
        self.items.create(inbox.id, todo).await?;
        Ok(())
    }
}
