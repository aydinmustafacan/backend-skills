use std::{
    hash::{BuildHasher, RandomState},
    time::Duration,
};

use crate::AppError;

const ATTEMPTS: u32 = 8;

/// Run a read-modify-write `operation` again while it fails with `AppError::ConcurrentModification`,
/// waiting a short, jittered, growing delay between attempts. After the last attempt the conflict is
/// returned (409). Any other result is returned at once.
pub async fn retry_on_conflict<T, F, Fut>(mut operation: F) -> Result<T, AppError>
where
    F: FnMut() -> Fut,
    Fut: Future<Output = Result<T, AppError>>,
{
    let mut attempt = 1;
    loop {
        match operation().await {
            Err(AppError::ConcurrentModification) if attempt < ATTEMPTS => {
                tokio::time::sleep(backoff(attempt)).await;
                attempt += 1;
            }
            result => return result,
        }
    }
}

/// Up to `attempt` milliseconds, randomised so that writers that collided do not collide again.
fn backoff(attempt: u32) -> Duration {
    let jitter = RandomState::new().hash_one(attempt) % 1_000;
    Duration::from_micros(u64::from(attempt) * jitter)
}

#[cfg(test)]
mod tests {
    use std::sync::atomic::{AtomicU32, Ordering};

    use super::*;

    #[tokio::test]
    async fn retries_a_conflict_until_the_operation_succeeds() {
        let calls = AtomicU32::new(0);

        let result = retry_on_conflict(|| async {
            match calls.fetch_add(1, Ordering::SeqCst) {
                0 | 1 => Err(AppError::ConcurrentModification),
                _ => Ok("saved"),
            }
        })
        .await;

        assert_eq!(result.unwrap(), "saved");
    }

    #[tokio::test]
    async fn gives_up_after_the_last_attempt() {
        let calls = AtomicU32::new(0);

        let result: Result<(), _> = retry_on_conflict(|| async {
            calls.fetch_add(1, Ordering::SeqCst);
            Err(AppError::ConcurrentModification)
        })
        .await;

        assert!(matches!(result, Err(AppError::ConcurrentModification)));
        assert_eq!(calls.load(Ordering::SeqCst), ATTEMPTS);
    }

    #[tokio::test]
    async fn does_not_retry_other_errors() {
        let calls = AtomicU32::new(0);

        let result: Result<(), _> = retry_on_conflict(|| async {
            calls.fetch_add(1, Ordering::SeqCst);
            Err(AppError::NotFound("basket"))
        })
        .await;

        assert!(matches!(result, Err(AppError::NotFound(_))));
        assert_eq!(calls.load(Ordering::SeqCst), 1);
    }
}
