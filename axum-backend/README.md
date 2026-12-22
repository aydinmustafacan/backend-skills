# Axum modules

An Axum API split into Cargo crates the way `spring-boot-graalpy` is split into Gradle modules. Each feature has controller, service, repository and model layers. A small dependency-injection container, driven by `#[derive(Component)]`, wires them together.

## Modules

| Crate (directory) | Depends on | Contains |
| --- | --- | --- |
| `app-core` (`core/`) | `app-core-macros` | DI container, `Module` / `Controller` traits, `AppError`, `RepositoryError`, validation, retry, `Clock` |
| `app-core-macros` (`core-macros/`) | `syn`, `quote` | `#[derive(Component)]` (a proc macro needs its own crate) |
| `todos` | `app-core` | subdomains `lists` and `items`, plus the `ShoppingList` port |
| `shopping` | `app-core` | subdomains `items` (catalog) and `basket`, plus the `CheckoutListener` port |
| `general` | `todos`, `shopping` | adapters that bind each port to the other module's service |
| `application` | all of the above | `main.rs`, the module list, the router, integration tests |

`todos` and `shopping` are independent at compile time: neither lists the other in its `Cargo.toml`, so `use shopping::...` inside `todos` fails with `unresolved import`. The core crate is called `app-core` because a crate named `core` would shadow Rust's built-in `core` crate, which macros such as serde's rely on.

Each module declares a port with a no-op default. `general` is configured after both and replaces the defaults:

- `BasketShoppingList` (todos → shopping): an item tagged `shopping` in a list with an `owner_id` adds that item to the owner's basket. It uses the catalog price when the catalog knows the item.
- `TodoCheckoutListener` (shopping → todos): a checkout adds a "Pick up order …" item to the owner's `Inbox` list. The `Inbox` list is created on first use.

Neither cross-module action is in the same transaction as the write that triggers it. If the second step fails, the first write stays and the error is returned. Add an outbox if that matters.

## Layout of a feature module

Every subdomain has one file per layer, and wires its own components in its parent file. That parent file plays the role of `wiring.py` in the Spring project.

```text
shopping/src/
  lib.rs                     declares subdomains, exports ShoppingModule
  module.rs                  ShoppingModule: configure() + routes() for all subdomains
  items.rs                   configure() + routes() for the catalog
  items/
    controller.rs            ItemController: routes and handlers
    service.rs               ItemService: business rules
    repository.rs            ItemRepository: storage contract (trait)
    repository/in_memory.rs  InMemoryItemRepository: an adapter
    model.rs                 Item: stored data
    dto.rs                   request bodies
  basket.rs                  configure() + routes() for baskets
  basket/
    controller.rs  service.rs  repository.rs  repository/in_memory.rs  model.rs  dto.rs
    ports.rs                 CheckoutListener port + NoCheckoutListener default
```

`todos` follows the same layout with `lists/` and `items/`. `description/service.rs` holds the description rules that both subdomains share, and `ports.rs` holds the `ShoppingList` port. Subdomains of one module may use each other's services and repositories directly. Other modules are reached only through ports.

## Dependency injection

Components are singletons. Constructor injection works by field type, as in Spring:

```rust
#[derive(Component)]
pub struct BasketService {
    repository: Arc<dyn BasketRepository>,         // interface: whatever is bound to it
    catalog: Arc<ItemService>,                     // concrete component
    checkout_listener: Arc<dyn CheckoutListener>,
}

#[derive(Component)]
#[component(provides(dyn BasketRepository))]      // may be bound to this interface
pub struct InMemoryBasketRepository {
    #[inject(default)]                             // not injected: Default::default()
    store: Arc<RwLock<HashMap<Uuid, Basket>>>,
}
```

Each subdomain registers its components:

```rust
container
    .bind::<dyn BasketRepository, InMemoryBasketRepository>()  // interface -> implementation
    .component::<BasketService>()                               // concrete type as itself
    .component::<BasketController>()
    .bind::<dyn CheckoutListener, NoCheckoutListener>();        // port default
```

- **Overriding.** A later binding of the same type replaces an earlier one. `application::bootstrap::MODULES` configures modules in order, `general` last. Tests apply their overrides after all modules, for example `container.instance::<dyn Clock>(Arc::new(FixedClock))`.
- **Fail at startup.** `ContainerBuilder::build` constructs every component before the server listens. A missing binding or a dependency cycle stops startup, and the error names the chain that caused it.
- **Cycles.** Inject `Lazy<T>` on one side of a cycle. `BasketShoppingList` uses `Lazy<BasketService>` to break BasketService → CheckoutListener → TodoItemService → ShoppingList → BasketService.
- **Controllers.** Controllers are components too. `Controller::router` gives each controller its own routes, with the controller as Axum state, so handlers reach their service through `State<Arc<Self>>`.
- **Static checks.** `#[component(provides(dyn Trait))]` fails to compile unless the type implements the trait. Bindings themselves are resolved when the application starts, not at compile time.

### Other ways to do DI in Rust

- **Manual composition root**: the previous version of this project. Wiring is checked at compile time and needs no macros, but every new dependency means editing the bootstrap code by hand.
- **Generic "has" traits**: each service takes an `impl HasX`-style bound. Everything is checked at compile time with no runtime lookup, but the generics spread through every signature.
- **External crates**: `shaku` checks module wiring at compile time, and `dill` resolves at runtime with `#[component]` and `#[interface]` attributes. Either replaces the container in `core/src/di.rs` without changing the layering.
- **Automatic discovery**, like Spring's component scan: the `inventory` or `linkme` crates could let `#[derive(Component)]` register itself without a `configure` call. It is left out here because explicit per-module `configure` keeps the order of overrides visible.

## Persistence

Repositories are traits; services hold `Arc<dyn …Repository>`. The in-memory adapters keep data in shared maps, so data disappears when the process stops. To use PostgreSQL, MySQL or MongoDB:

1. Implement the repository traits in new adapter modules.
2. Create the pool once, for example as a component or with `container.instance(...)`.
3. Bind the adapters in place of the in-memory ones.

Translate driver errors to `RepositoryError`:

| `RepositoryError` | Use for | Client sees |
| --- | --- | --- |
| `Duplicate` | a unique index was violated | 409 |
| `VersionConflict` | an optimistic-locking write failed | retried, then 409 |
| `Unavailable` | any other storage failure | generic 500; details are logged |

Baskets use optimistic locking. `BasketRepository::update` only writes the version it read. Basket operations run in `retry_on_conflict`, which retries with a short jittered backoff, so concurrent adds to one basket are not lost. One open basket per owner is enforced by `insert`, which corresponds to a partial unique index in a database. Catalog names are unique.

## Run

Requires the pinned toolchain (`rust-toolchain.toml`, Rust 1.100.1, edition 2024).

```sh
cargo run -p application
```

The server listens on `127.0.0.1:3000` by default. Set `APP_ADDRESS` to another socket address, and `RUST_LOG` to control tracing.

```sh
curl -X POST localhost:3000/api/shopping/items -H 'content-type: application/json' -d '{"name":"Milk","unit_price_cents":120}'
curl -X POST localhost:3000/api/todos/lists -H 'content-type: application/json' -d '{"name":"Groceries","description":"Weekly","owner_id":"ada"}'
curl -X POST localhost:3000/api/todos/lists/<list id>/items -H 'content-type: application/json' -d '{"title":"Milk","description":"2 l","tags":["shopping"],"quantity":2}'
curl localhost:3000/api/shopping/baskets/ada            # milk x2 at 120
curl -X POST localhost:3000/api/shopping/baskets/ada/checkout
curl localhost:3000/api/todos/lists                     # ada now has an Inbox with "Pick up order …"
```

## Code quality

```sh
bash scripts/check.sh
```

This runs the same checks as CI (`.github/workflows/axum-backend.yml`):

- `cargo fmt --check`
- `cargo check`
- Clippy with warnings treated as errors
- every test in the workspace

Unit tests sit next to logic that is easy to get wrong: the container, the retry, and basket pricing. Integration tests in `application/tests/` drive the real router for each module and for the connection between them. They also prove that `todos` and `shopping` each run without the other.

## API

| Method | Path | Result |
| --- | --- | --- |
| GET | `/health` | Health check |
| GET | `/api/todos/lists` | List todo lists |
| POST | `/api/todos/lists` | Create a list from `{ "name", "description", "owner_id"? }` |
| GET | `/api/todos/lists/{list_id}` | Get a list |
| PUT | `/api/todos/lists/{list_id}` | Replace list fields from `{ "name", "description" }` |
| GET | `/api/todos/lists/{list_id}/items` | List items in a list |
| POST | `/api/todos/lists/{list_id}/items` | Create an item from `{ "title", "description", "tags"?, "quantity"? }` |
| GET | `/api/todos/lists/{list_id}/items/{id}` | Get an item |
| PUT | `/api/todos/lists/{list_id}/items/{id}` | Replace item fields from `{ "title", "description", "completed" }` |
| DELETE | `/api/todos/lists/{list_id}/items/{id}` | Delete an item |
| GET | `/api/shopping/items` | List the catalog |
| POST | `/api/shopping/items` | Create a catalog item from `{ "name", "unit_price_cents" }` (409 if the name exists) |
| GET | `/api/shopping/items/{id}` | Get a catalog item |
| PUT | `/api/shopping/items/{id}` | Reprice from `{ "unit_price_cents" }` |
| DELETE | `/api/shopping/items/{id}` | Remove from the catalog |
| GET | `/api/shopping/baskets/{owner_id}` | The owner's open basket, created on first use |
| POST | `/api/shopping/baskets/{owner_id}/items` | Add `{ "name", "quantity"?, "unit_price_cents"? }`; without a price, the catalog price is used (0 if unknown) |
| DELETE | `/api/shopping/baskets/{owner_id}/items/{name}` | Remove an item |
| POST | `/api/shopping/baskets/{owner_id}/checkout` | Check out; the basket becomes an order |
| GET | `/api/shopping/baskets/{owner_id}/orders` | The owner's checked-out baskets |

Descriptions are trimmed, must have 1 to 2000 characters, and get `Processed at: <UTC timestamp>` appended. Tags are trimmed, lower-cased and deduplicated, and are set when an item is created. Prices are integer cents, to avoid floating-point rounding. List deletion is deferred until a cascade or transaction policy is defined.

## Adding a module

1. Create `<name>/Cargo.toml` depending on `app-core`, and add the directory to `members` in the root `Cargo.toml`.
2. Give each subdomain the layer files and a `configure` + `routes` pair, and implement `Module` in `module.rs`.
3. If it needs another feature module, declare a port with a no-op default and bind an adapter in `general`.
4. Add the crate to `application/Cargo.toml` and to `MODULES` in `application/src/bootstrap.rs`.
