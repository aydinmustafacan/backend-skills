//! The composition root, like the `application` Gradle module: the only crate that lists every module.

pub mod bootstrap;

use app_core::{Container, DiError, Module};
use axum::{Router, routing::get};
use tower_http::trace::TraceLayer;

/// `/health` plus every module's routes under `/api`.
pub fn app(container: &Container, modules: &[&dyn Module]) -> Result<Router, DiError> {
    let mut api = Router::new();
    for module in modules {
        api = api.merge(module.routes(container)?);
    }
    Ok(Router::new()
        .route("/health", get(|| async { "ok" }))
        .nest("/api", api)
        .layer(TraceLayer::new_for_http()))
}
