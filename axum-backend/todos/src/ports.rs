//! What todos needs from outside, declared on todos' own terms.
//!
//! todos never depends on another feature module. A composing module (`general`) binds an adapter to
//! this port; when none does, the no-op default keeps todos working on its own.

use app_core::{AppError, Component};
use async_trait::async_trait;

#[async_trait]
pub trait ShoppingList: Send + Sync {
    /// Put `quantity` x `item` on the owner's shopping list.
    async fn add(&self, owner_id: &str, item: &str, quantity: u32) -> Result<(), AppError>;
}

#[derive(Component)]
#[component(provides(dyn ShoppingList))]
pub struct NoShoppingList;

#[async_trait]
impl ShoppingList for NoShoppingList {
    async fn add(&self, _owner_id: &str, _item: &str, _quantity: u32) -> Result<(), AppError> {
        Ok(())
    }
}
