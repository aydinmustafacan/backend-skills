use std::sync::Arc;

use chrono::SecondsFormat;

use crate::error::AppError;

use super::clock::Clock;

#[derive(Clone)]
pub struct DescriptionService {
    clock: Arc<dyn Clock>,
}

impl DescriptionService {
    pub fn new(clock: Arc<dyn Clock>) -> Self {
        Self { clock }
    }

    pub fn process(&self, description: String) -> Result<String, AppError> {
        let description = description.trim();
        if description.is_empty() || description.chars().count() > 2_000 {
            return Err(AppError::BadRequest(
                "description must contain 1 to 2000 characters".to_owned(),
            ));
        }

        let timestamp = self.clock.now().to_rfc3339_opts(SecondsFormat::Secs, true);
        Ok(format!("{description}\nProcessed at: {timestamp}"))
    }
}
