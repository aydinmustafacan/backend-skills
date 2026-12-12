use serde::Serialize;
use uuid::Uuid;

/// Items tagged with this are put on the list owner's shopping list when created.
pub const SHOPPING_TAG: &str = "shopping";

#[derive(Clone, Debug, Serialize)]
pub struct TodoItem {
    pub id: Uuid,
    pub list_id: Uuid,
    pub title: String,
    pub description: String,
    pub completed: bool,
    /// Lower case, unique, sorted. Set when the item is created.
    pub tags: Vec<String>,
}
