use std::sync::Arc;

use app_core::{AppError, Component, clock::Clock, validation};
use chrono::SecondsFormat;

#[derive(Component)]
pub struct DescriptionService {
    clock: Arc<dyn Clock>,
}

impl DescriptionService {
    /// Trims the description, requires 1 to 2000 characters and appends when it was processed.
    pub fn process(&self, description: &str) -> Result<String, AppError> {
        let description = validation::text("description", description, 2_000)?;
        let timestamp = self.clock.now().to_rfc3339_opts(SecondsFormat::Secs, true);
        Ok(format!("{description}\nProcessed at: {timestamp}"))
    }
}
