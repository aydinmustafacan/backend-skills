use serde::Serialize;
use uuid::Uuid;

#[derive(Clone, Debug, Serialize)]
pub struct Item {
    pub id: Uuid,
    /// Normalised with [`normalise_name`]; unique in the catalog.
    pub name: String,
    pub unit_price_cents: u64,
}

pub fn normalise_name(name: &str) -> String {
    name.trim().to_lowercase()
}
