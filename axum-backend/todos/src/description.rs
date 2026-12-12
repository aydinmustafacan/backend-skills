//! Description rules shared by lists and items.

pub mod service;

use app_core::ContainerBuilder;

pub fn configure(container: &mut ContainerBuilder) {
    container.component::<service::DescriptionService>();
}
