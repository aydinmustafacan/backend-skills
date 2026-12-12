//! What the basket needs from outside the shopping module, declared on its own terms.
//!
//! shopping never depends on another feature module. A composing module (`general`) binds an adapter to
//! this port; when none does, the no-op default keeps the basket working on its own.

use app_core::{AppError, Component};
use async_trait::async_trait;

use super::model::Basket;

#[async_trait]
pub trait CheckoutListener: Send + Sync {
    /// Called after a basket has been checked out.
    async fn basket_checked_out(&self, basket: &Basket) -> Result<(), AppError>;
}

#[derive(Component)]
#[component(provides(dyn CheckoutListener))]
pub struct NoCheckoutListener;

#[async_trait]
impl CheckoutListener for NoCheckoutListener {
    async fn basket_checked_out(&self, _basket: &Basket) -> Result<(), AppError> {
        Ok(())
    }
}
