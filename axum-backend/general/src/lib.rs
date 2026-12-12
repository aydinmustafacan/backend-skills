//! The only module that knows both todos and shopping. It connects them with adapters that implement
//! each module's port using the other module's service; neither module knows the other exists.

pub mod adapters;
mod module;

pub use module::GeneralModule;
