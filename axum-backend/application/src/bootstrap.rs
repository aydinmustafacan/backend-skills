use app_core::{Container, ContainerBuilder, CoreModule, DiError, Module};
use general::GeneralModule;
use shopping::ShoppingModule;
use todos::TodosModule;

/// Every module, in configuration order: `general` comes after the modules whose ports it binds.
pub const MODULES: [&dyn Module; 4] = [&CoreModule, &TodosModule, &ShoppingModule, &GeneralModule];

/// Configures `modules` in order, applies `overrides` last (tests use it to swap in fakes), then builds
/// every component. Fails, naming the dependency chain, on a missing binding or a dependency cycle.
pub fn build_container(
    modules: &[&dyn Module],
    overrides: impl FnOnce(&mut ContainerBuilder),
) -> Result<Container, DiError> {
    let mut builder = ContainerBuilder::new();
    for module in modules {
        tracing::debug!(module = module.name(), "configuring module");
        module.configure(&mut builder);
    }
    overrides(&mut builder);
    builder.build()
}
