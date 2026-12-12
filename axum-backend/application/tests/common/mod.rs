//! Drives the real router with `oneshot`, no socket.
#![allow(dead_code)] // each test binary uses a different part of this file

use app_core::{ContainerBuilder, Module};
use application::{
    app,
    bootstrap::{MODULES, build_container},
};
use axum::{
    Router,
    body::{Body, to_bytes},
    http::{Request, StatusCode},
};
use serde_json::Value;
use tower::ServiceExt;

/// The whole application, every module, default bindings.
pub fn application() -> Router {
    application_with(|_| {})
}

/// The whole application, with `overrides` applied after every module's bindings.
pub fn application_with(overrides: impl FnOnce(&mut ContainerBuilder)) -> Router {
    modules_with(&MODULES, overrides)
}

/// Only `modules`, as if the others were never compiled in.
pub fn modules_with(
    modules: &[&dyn Module],
    overrides: impl FnOnce(&mut ContainerBuilder),
) -> Router {
    let container = build_container(modules, overrides).expect("container builds");
    app(&container, modules).expect("routes build")
}

pub async fn request(
    app: &Router,
    method: &str,
    uri: &str,
    body: Option<Value>,
) -> (StatusCode, Value) {
    let mut builder = Request::builder().method(method).uri(uri);
    let body = match body {
        Some(value) => {
            builder = builder.header("content-type", "application/json");
            Body::from(value.to_string())
        }
        None => Body::empty(),
    };
    let response = app
        .clone()
        .oneshot(builder.body(body).unwrap())
        .await
        .unwrap();
    let status = response.status();
    let bytes = to_bytes(response.into_body(), usize::MAX).await.unwrap();
    let value = if bytes.is_empty() {
        Value::Null
    } else {
        serde_json::from_slice(&bytes).unwrap()
    };
    (status, value)
}

pub async fn get(app: &Router, uri: &str) -> (StatusCode, Value) {
    request(app, "GET", uri, None).await
}

pub async fn post(app: &Router, uri: &str, body: Value) -> (StatusCode, Value) {
    request(app, "POST", uri, Some(body)).await
}

pub async fn put(app: &Router, uri: &str, body: Value) -> (StatusCode, Value) {
    request(app, "PUT", uri, Some(body)).await
}

pub async fn delete(app: &Router, uri: &str) -> (StatusCode, Value) {
    request(app, "DELETE", uri, None).await
}
