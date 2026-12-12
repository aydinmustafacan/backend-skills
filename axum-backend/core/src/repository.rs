/// What a repository adapter reports. Each adapter translates its driver's errors to these.
#[derive(Debug)]
pub enum RepositoryError {
    /// Optimistic locking: the record changed since it was read. Services retry (see `retry`).
    VersionConflict,
    /// A uniqueness rule would be broken (a unique index, in a database).
    Duplicate,
    /// The storage backend failed. Logged; clients get a generic 500.
    Unavailable(String),
}

pub type RepositoryResult<T> = Result<T, RepositoryError>;
