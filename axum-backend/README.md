# Axum feature modules

A small Todo API that groups HTTP handlers, business rules, and persistence by resource inside a feature. The names mirror familiar Spring Boot layers without adding a framework around Axum.

```text
src/
  main.rs                  server startup and configuration
  bootstrap.rs             choose implementations and wire dependencies
  lib.rs                   root router
  app_context.rs           shared dependencies
  error.rs                 HTTP error responses
  features.rs              declares feature modules
  features/
    todos.rs               combines resource routers
    todos/
      repository_error.rs  shared persistence error
      description.rs       declares description modules
      description/
        clock.rs           injectable clock
        service.rs         shared description rules
      lists.rs             declares list modules
      lists/
        controller.rs      list routes
        service.rs         list business rules
        repository.rs      list storage contract
        repository/
          in_memory.rs     in-memory adapter
        entity.rs          TodoList
        payload.rs         list request bodies
      items.rs             declares item modules
      items/
        controller.rs      item routes
        service.rs         item business rules
        repository.rs      item storage contract
        repository/
          in_memory.rs     in-memory adapter
        entity.rs          TodoItem
        payload.rs         item request bodies
```

## Dependency injection

`bootstrap::build_app_context` is the composition root. At startup, `main.rs` calls it once, then gives the result to Axum's router. Bootstrap chooses the concrete list and item repositories, constructs one `DescriptionService`, and injects them through `AppContext::with_dependencies`, which constructs the list and item services. Axum's `State<AppContext>` extractor gives each controller its service. Each service holds an `Arc<dyn ...Repository>`, so its logic depends on storage contracts rather than drivers. Both services receive the same description service; the item service also receives the list repository to verify its parent exists. Cloning the context shares dependencies rather than copying data.

The in-memory adapters use shared maps, so data disappears when the process stops. To use PostgreSQL, MySQL, or MongoDB, implement both repository traits in adapter modules, create the connections or pools in `bootstrap`, and pass the adapters to `AppContext::with_dependencies`. Translate driver failures to `RepositoryError`; clients receive a generic 500 response while the server logs the details. Schema setup, migrations, and mapping database records remain specific to each adapter. Operations that span both resources need a database transaction or equivalent consistency strategy when durable storage is introduced.

The shared description service trims incoming text, requires 1 to 2000 characters, and appends `Processed at: <UTC timestamp>` on both create and update. The request must contain the raw description; the stored description includes the suffix. Its `Clock` dependency allows deterministic tests.

## Run

Requires a Rust toolchain supporting edition 2024.

```sh
cargo run
```

The server listens on `127.0.0.1:3000` by default. Set `APP_ADDRESS` to another socket address and `RUST_LOG` to control tracing.

```sh
curl http://127.0.0.1:3000/health
curl -X POST http://127.0.0.1:3000/api/todos/lists -H 'content-type: application/json' -d '{"name":"Groceries","description":"Weekly shopping"}'
curl http://127.0.0.1:3000/api/todos/lists
```

## Code quality

The repository pins Rust 1.92.0 and installs `rustfmt` and Clippy through `rust-toolchain.toml` when using `rustup`. Run the same checks locally that CI runs on pushes and pull requests:

```sh
bash scripts/check.sh
```

The script runs `cargo fmt --check`, `cargo check`, Clippy with warnings treated as errors, and tests across all targets and features. Clippy plus the compiler's built-in lints fill the Error Prone role for this Rust project. No custom `rustfmt.toml` or `clippy.toml` is needed while their defaults fit the codebase.

## API

| Method | Path | Result |
| --- | --- | --- |
| GET | `/health` | Health check |
| GET | `/api/todos/lists` | List todo lists |
| POST | `/api/todos/lists` | Create a list from `{ "name": "...", "description": "..." }` |
| GET | `/api/todos/lists/{list_id}` | Get a list |
| PUT | `/api/todos/lists/{list_id}` | Replace list fields from `{ "name": "...", "description": "..." }` |
| GET | `/api/todos/lists/{list_id}/items` | List items in a list |
| POST | `/api/todos/lists/{list_id}/items` | Create an item from `{ "title": "...", "description": "..." }` |
| GET | `/api/todos/lists/{list_id}/items/{id}` | Get an item |
| PUT | `/api/todos/lists/{list_id}/items/{id}` | Replace item fields from `{ "title": "...", "description": "...", "completed": true }` |
| DELETE | `/api/todos/lists/{list_id}/items/{id}` | Delete an item |

List deletion is deferred until a storage-backed cascade or transaction policy is defined. Run `cargo test` to exercise the API. Add another resource under `src/features/todos` when it belongs to the Todo domain, or create a sibling feature under `src/features` for a separate domain.
