pub mod description;
pub mod items;
pub mod lists;
pub mod repository_error;

pub fn router() -> axum::Router<crate::app_context::AppContext> {
    lists::controller::router().merge(items::controller::router())
}
