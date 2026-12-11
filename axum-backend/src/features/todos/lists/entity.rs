use serde::Serialize;
use uuid::Uuid;

#[derive(Clone, Debug, Serialize)]
pub struct TodoList {
    pub id: Uuid,
    pub name: String,
    pub description: String,
}
