use app_core::AppError;
use serde::Serialize;
use uuid::Uuid;

use crate::items::model::normalise_name;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum BasketStatus {
    Open,
    CheckedOut,
}

#[derive(Clone, Debug, Serialize)]
pub struct BasketItem {
    /// Normalised like catalog item names.
    pub name: String,
    pub quantity: u32,
    pub unit_price_cents: u64,
}

#[derive(Clone, Debug, Serialize)]
pub struct Basket {
    pub id: Uuid,
    pub owner_id: String,
    pub items: Vec<BasketItem>,
    pub status: BasketStatus,
    pub total_cents: u64,
    /// Optimistic locking: a write only succeeds against the version it read.
    pub version: u64,
}

impl Basket {
    pub fn open(owner_id: String) -> Self {
        Self {
            id: Uuid::new_v4(),
            owner_id,
            items: Vec::new(),
            status: BasketStatus::Open,
            total_cents: 0,
            version: 0,
        }
    }

    /// Adds `quantity` of an item, merging with an item of the same name. A non-zero price replaces the
    /// item's price, so a priced add fills in an item added before the catalog knew it.
    pub fn add(
        &mut self,
        name: &str,
        quantity: u32,
        unit_price_cents: u64,
    ) -> Result<(), AppError> {
        let name = normalise_name(name);
        match self.items.iter_mut().find(|item| item.name == name) {
            Some(item) => {
                item.quantity = item
                    .quantity
                    .checked_add(quantity)
                    .ok_or_else(|| AppError::BadRequest("quantity is too large".to_owned()))?;
                if unit_price_cents > 0 {
                    item.unit_price_cents = unit_price_cents;
                }
            }
            None => self.items.push(BasketItem {
                name,
                quantity,
                unit_price_cents,
            }),
        }
        self.recalculate();
        Ok(())
    }

    /// Whether an item of that name was in the basket.
    pub fn remove(&mut self, name: &str) -> bool {
        let name = normalise_name(name);
        let before = self.items.len();
        self.items.retain(|item| item.name != name);
        self.recalculate();
        self.items.len() < before
    }

    pub fn item_count(&self) -> u64 {
        self.items.iter().map(|item| u64::from(item.quantity)).sum()
    }

    fn recalculate(&mut self) {
        self.total_cents = self.items.iter().fold(0, |total, item| {
            total.saturating_add(u64::from(item.quantity).saturating_mul(item.unit_price_cents))
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn basket() -> Basket {
        Basket::open("ada".to_owned())
    }

    #[test]
    fn total_is_quantity_times_price_summed_over_items() {
        let mut basket = basket();

        basket.add("Coffee", 2, 750).unwrap();
        basket.add("Tea", 1, 325).unwrap();

        assert_eq!(basket.total_cents, 1_825);
    }

    #[test]
    fn adding_an_item_again_merges_by_name_ignoring_case_and_spaces() {
        let mut basket = basket();

        basket.add("Coffee", 2, 750).unwrap();
        basket.add("  coffee ", 3, 750).unwrap();

        assert_eq!(basket.items.len(), 1);
        assert_eq!(basket.items[0].quantity, 5);
    }

    #[test]
    fn a_priced_add_fills_in_an_unpriced_item() {
        let mut basket = basket();

        basket.add("Milk", 1, 0).unwrap();
        basket.add("Milk", 1, 120).unwrap();

        assert_eq!(basket.total_cents, 240);
    }

    #[test]
    fn an_unpriced_add_keeps_the_known_price() {
        let mut basket = basket();

        basket.add("Milk", 1, 120).unwrap();
        basket.add("Milk", 1, 0).unwrap();

        assert_eq!(basket.total_cents, 240);
    }

    #[test]
    fn removing_an_item_lowers_the_total() {
        let mut basket = basket();
        basket.add("Coffee", 2, 750).unwrap();
        basket.add("Tea", 1, 325).unwrap();

        let removed = basket.remove("TEA");

        assert!(removed);
        assert_eq!(basket.total_cents, 1_500);
    }

    #[test]
    fn a_quantity_overflow_is_rejected() {
        let mut basket = basket();
        basket.add("Coffee", u32::MAX, 1).unwrap();

        let result = basket.add("Coffee", 1, 1);

        assert!(matches!(result, Err(AppError::BadRequest(_))));
    }
}
