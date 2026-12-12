use serde::Deserialize;

#[derive(Deserialize)]
pub struct CreateTodoItem {
    pub title: String,
    pub description: String,
    #[serde(default)]
    pub tags: Vec<String>,
    /// How many to buy, for an item tagged `shopping`.
    #[serde(default = "one")]
    pub quantity: u32,
}

#[derive(Deserialize)]
pub struct UpdateTodoItem {
    pub title: String,
    pub description: String,
    pub completed: bool,
}

fn one() -> u32 {
    1
}
