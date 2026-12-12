use app_core::{AppError, Component, Lazy};
use async_trait::async_trait;
use shopping::basket::{dto::AddBasketItem, service::BasketService};
use todos::ports::ShoppingList;

/// todos' `ShoppingList` port -> shopping: a `shopping` todo puts its item in the owner's basket, at the
/// catalog price when the catalog knows the item.
///
/// `Lazy` breaks the cycle
/// BasketService -> CheckoutListener -> TodoItemService -> ShoppingList -> BasketService.
#[derive(Component)]
#[component(provides(dyn ShoppingList))]
pub struct BasketShoppingList {
    baskets: Lazy<BasketService>,
}

#[async_trait]
impl ShoppingList for BasketShoppingList {
    async fn add(&self, owner_id: &str, item: &str, quantity: u32) -> Result<(), AppError> {
        let item = AddBasketItem {
            name: item.to_owned(),
            quantity,
            unit_price_cents: None,
        };
        self.baskets.get().add_item(owner_id, item).await?;
        Ok(())
    }
}
