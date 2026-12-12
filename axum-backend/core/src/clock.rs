use chrono::{DateTime, Utc};

use crate::Component;

/// The current time, injectable so tests can fix it.
pub trait Clock: Send + Sync {
    fn now(&self) -> DateTime<Utc>;
}

#[derive(Component)]
#[component(provides(dyn Clock))]
pub struct SystemClock;

impl Clock for SystemClock {
    fn now(&self) -> DateTime<Utc> {
        Utc::now()
    }
}
