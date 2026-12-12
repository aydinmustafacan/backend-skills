use serde::Serialize;
use uuid::Uuid;

#[derive(Clone, Debug, Serialize)]
pub struct TodoList {
    pub id: Uuid,
    pub owner_id: Option<String>,
    pub name: String,
    pub description: String,
}
