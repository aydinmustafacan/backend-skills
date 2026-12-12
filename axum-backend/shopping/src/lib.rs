//! Shopping: the product catalog (`items`) and per-owner baskets (`basket`). Depends only on `app_core`;
//! what the basket needs from outside is declared as a port (`basket::ports`), which `general` connects
//! to the todos module.
//!
//! Each subdomain has one file per layer: `controller` -> `service` -> `repository` (+ adapters), with
//! `model` and `dto`, and wires its own components in its `configure` and `routes` functions.
//! Subdomains of one module may call each other's services directly (the basket asks the catalog for
//! prices); other modules are only reached through ports.

pub mod basket;
pub mod items;
mod module;

pub use module::ShoppingModule;
