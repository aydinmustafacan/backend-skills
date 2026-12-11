#[derive(Debug)]
pub struct RepositoryError(pub String);

pub type RepositoryResult<T> = Result<T, RepositoryError>;
