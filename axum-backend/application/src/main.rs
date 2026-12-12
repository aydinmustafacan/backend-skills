use std::net::SocketAddr;

use application::{
    app,
    bootstrap::{MODULES, build_container},
};

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env().unwrap_or_else(|_| "info".into()),
        )
        .init();

    let address: SocketAddr = std::env::var("APP_ADDRESS")
        .unwrap_or_else(|_| "127.0.0.1:3000".to_owned())
        .parse()?;
    // Build every component before listening, so wiring mistakes stop startup.
    let container = build_container(&MODULES, |_| {})?;
    let router = app(&container, &MODULES)?;
    let listener = tokio::net::TcpListener::bind(address).await?;
    tracing::info!(%address, "listening");
    axum::serve(listener, router).await?;
    Ok(())
}
