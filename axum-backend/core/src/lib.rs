//! The shared kernel every feature module depends on, like the `core` Gradle module of
//! spring-boot-graalpy: dependency injection, the module and controller contracts, HTTP and repository
//! errors, validation helpers and the clock. Feature modules depend on this crate and never on each other.

// Lets `#[derive(Component)]`, which expands to `::app_core::...` paths, also work inside this crate.
extern crate self as app_core;

pub mod clock;
pub mod di;
pub mod error;
pub mod module;
pub mod repository;
pub mod retry;
pub mod validation;

pub use app_core_macros::Component;
pub use di::{Component, Container, ContainerBuilder, DiError, Lazy};
pub use error::AppError;
pub use module::{Controller, CoreModule, Module};
pub use repository::{RepositoryError, RepositoryResult};
