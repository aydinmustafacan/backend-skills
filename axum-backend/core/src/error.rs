use axum::{
    Json,
    http::StatusCode,
    response::{IntoResponse, Response},
};
use serde::Serialize;

use crate::repository::RepositoryError;

/// The errors services return; each maps to one HTTP status.
#[derive(Debug)]
pub enum AppError {
    BadRequest(String),
    NotFound(&'static str),
    Conflict(String),
    /// A write lost an optimistic-locking race. `retry_on_conflict` retries these.
    ConcurrentModification,
    Internal,
}

#[derive(Serialize)]
struct ErrorBody {
    error: String,
}

impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        let (status, message) = match self {
            Self::BadRequest(message) => (StatusCode::BAD_REQUEST, message),
            Self::NotFound(resource) => (StatusCode::NOT_FOUND, format!("{resource} not found")),
            Self::Conflict(message) => (StatusCode::CONFLICT, message),
            Self::ConcurrentModification => (
                StatusCode::CONFLICT,
                "the resource was changed by another request, please retry".to_owned(),
            ),
            Self::Internal => (
                StatusCode::INTERNAL_SERVER_ERROR,
                "internal server error".to_owned(),
            ),
        };
        (status, Json(ErrorBody { error: message })).into_response()
    }
}

impl From<RepositoryError> for AppError {
    fn from(error: RepositoryError) -> Self {
        match error {
            RepositoryError::VersionConflict => Self::ConcurrentModification,
            RepositoryError::Duplicate => Self::Conflict("resource already exists".to_owned()),
            RepositoryError::Unavailable(details) => {
                tracing::error!(error = %details, "repository operation failed");
                Self::Internal
            }
        }
    }
}
