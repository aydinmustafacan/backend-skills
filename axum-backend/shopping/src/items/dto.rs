use serde::Deserialize;

#[derive(Deserialize)]
pub struct CreateItem {
    pub name: String,
    pub unit_price_cents: u64,
}

#[derive(Deserialize)]
pub struct RepriceItem {
    pub unit_price_cents: u64,
}
