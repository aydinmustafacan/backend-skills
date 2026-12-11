use serde::Deserialize;

#[derive(Deserialize)]
pub struct CreateTodoItem {
    pub title: String,
    pub description: String,
}

#[derive(Deserialize)]
pub struct UpdateTodoItem {
    pub title: String,
    pub description: String,
    pub completed: bool,
}
