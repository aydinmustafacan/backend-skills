pub mod app_context;
pub mod bootstrap;
pub mod error;
pub mod features;

use app_context::AppContext;
use axum::{Router, routing::get};
use tower_http::trace::TraceLayer;

pub fn app(context: AppContext) -> Router {
    Router::new()
        .route("/health", get(|| async { "ok" }))
        .nest("/api/todos", features::todos::router())
        .layer(TraceLayer::new_for_http())
        .with_state(context)
}
