//! Todo lists and their items. Depends only on `app_core`: what it needs from another module is declared
//! as a port (see [`ports`]), which `general` connects to the shopping module.
//!
//! Each subdomain (`lists`, `items`) has one file per layer:
//! `controller` -> `service` -> `repository` (+ adapters), with `model` (stored data) and `dto` (request
//! bodies), and wires its own components in its `configure` and `routes` functions.

pub mod description;
pub mod items;
pub mod lists;
mod module;
pub mod ports;

pub use module::TodosModule;
