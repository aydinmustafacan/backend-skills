use serde::Deserialize;

#[derive(Deserialize)]
pub struct AddBasketItem {
    pub name: String,
    #[serde(default = "one")]
    pub quantity: u32,
    /// Without it, the catalog price is used (0 for items the catalog does not know).
    pub unit_price_cents: Option<u64>,
}

fn one() -> u32 {
    1
}
