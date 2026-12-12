use serde::Deserialize;

#[derive(Deserialize)]
pub struct CreateTodoList {
    pub name: String,
    pub description: String,
    pub owner_id: Option<String>,
}

#[derive(Deserialize)]
pub struct UpdateTodoList {
    pub name: String,
    pub description: String,
}
