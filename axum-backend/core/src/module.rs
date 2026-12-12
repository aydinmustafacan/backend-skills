use std::sync::Arc;

use axum::Router;

use crate::{
    clock::{Clock, SystemClock},
    di::{Container, ContainerBuilder, DiError},
};

/// A feature module: registers its components and contributes routes (Python: `module.py`).
pub trait Module: Send + Sync {
    /// Used in logs.
    fn name(&self) -> &'static str;

    /// Register this module's components. Modules are configured in order and a later binding of the
    /// same type replaces an earlier one, which is how `general` replaces the ports' no-op defaults.
    fn configure(&self, container: &mut ContainerBuilder);

    /// HTTP routes, built from the controllers in the finished container. Mounted under `/api`.
    fn routes(&self, _container: &Container) -> Result<Router, DiError> {
        Ok(Router::new())
    }
}

/// A component that serves HTTP routes, with itself as the routes' state (Spring: `@RestController`).
///
/// ```text
/// impl Controller for TodoListController {
///     fn router(self: Arc<Self>) -> Router {
///         Router::new().route("/lists", get(Self::list)).with_state(self)
///     }
/// }
/// ```
pub trait Controller: Send + Sync + 'static {
    fn router(self: Arc<Self>) -> Router;
}

/// Components that belong to no feature: the system clock.
pub struct CoreModule;

impl Module for CoreModule {
    fn name(&self) -> &'static str {
        "core"
    }

    fn configure(&self, container: &mut ContainerBuilder) {
        container.bind::<dyn Clock, SystemClock>();
    }
}
