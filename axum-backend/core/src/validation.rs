use crate::AppError;

/// `value` trimmed, if it then has 1 to `max_chars` characters.
pub fn text(field: &str, value: &str, max_chars: usize) -> Result<String, AppError> {
    let value = value.trim();
    if value.is_empty() || value.chars().count() > max_chars {
        return Err(AppError::BadRequest(format!(
            "{field} must contain 1 to {max_chars} characters"
        )));
    }
    Ok(value.to_owned())
}
