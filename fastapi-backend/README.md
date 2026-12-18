# FastAPI backend

A FastAPI API served by uvicorn, split into modules the way `axum-backend` and `spring-boot-graalpy` are.
Controllers, services and repositories are classes that receive their dependencies through their
constructors. A small container wires them, and import-linter enforces the boundaries between modules.

## Quick start

```bash
uv sync
export JWT_SECRET=$(openssl rand -hex 32)
export ADMIN_EMAIL=admin@example.com ADMIN_PASSWORD=change-me-admin-password   # optional: catalog admin

# Optional: PostgreSQL. Without DATABASE_URL, data is kept in memory.
docker run -d -p 5432:5432 -e POSTGRES_USER=app -e POSTGRES_PASSWORD=app -e POSTGRES_DB=app postgres:17
export DATABASE_URL=postgresql+asyncpg://app:app@localhost:5432/app
uv run alembic upgrade head

uv run uvicorn app.main:create_app --factory --reload
```

OpenAPI docs are at http://localhost:8000/docs.

```bash
API=localhost:8000/api
CREDENTIALS='{"email": "me@example.com", "password": "correct-horse-battery"}'
curl -X POST $API/auth/register -H 'Content-Type: application/json' -d "$CREDENTIALS"
TOKEN=$(curl -s -X POST $API/auth/login -H 'Content-Type: application/json' -d "$CREDENTIALS" | jq -r .access_token)

curl -X POST $API/todos/lists -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name": "Groceries", "description": "Weekly"}'
curl -X POST $API/todos/lists/<list id>/items -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title": "Milk", "description": "2 l", "tags": ["shopping"], "quantity": 2}'
curl $API/shopping/basket -H "Authorization: Bearer $TOKEN"                  # milk x2
curl -X POST $API/shopping/basket/checkout -H "Authorization: Bearer $TOKEN"
curl $API/todos/lists -H "Authorization: Bearer $TOKEN"                      # now has an Inbox with "Pick up order …"
```

## Modules

| Package | May import | Contains |
| --- | --- | --- |
| `app.core` | (nothing in the app) | DI container, `Module` and `Controller` base classes, domain errors, settings, clock, retry, the SQLAlchemy `Database` |
| `app.security` | `core` | users, JWT access tokens, rotating refresh tokens, the route guard |
| `app.todos` | `core`, `security` | subdomains `lists` and `items`, plus the `ShoppingList` port |
| `app.shopping` | `core`, `security` | subdomains `items` (the catalog) and `basket`, plus the `CheckoutListener` port |
| `app.general` | all of the above | adapters that bind each port to the other module's service |
| `app.main` | everything | the composition root: `MODULES` and `create_app` |

`todos` and `shopping` never import each other. Each declares a port (an ABC with a no-op default).
`general` is configured after both, and replaces the defaults:

- `BasketShoppingList` (todos → shopping): an item tagged `shopping` adds that item to the owner's basket, at
  the catalog price when the catalog knows the item.
- `TodoCheckoutListener` (shopping → todos): a checkout adds a "Pick up order …" item to the owner's `Inbox`
  list, which is created on first use.

Neither cross-module action is in the same transaction as the write that triggers it. If the second step
fails, the first write stays and the error is returned. Add an outbox if that matters.

## Module boundaries (import-linter)

Python has no build-level module dependencies like Cargo or Gradle, so the contracts in `pyproject.toml`
(`[tool.importlinter]`) enforce them. Each contract checks indirect imports too: todos importing something
that imports shopping is also a violation.

| Contract | Rule |
| --- | --- |
| `todos-shopping-independent` | `app.todos` and `app.shopping` never import each other |
| `module-layers` | `main` → `general` → `todos` \| `shopping` → `security` → `core`: a module only imports modules below it |
| `subdomain-layers` | inside each subdomain, `controller` → `service` → `repository` |
| `services-without-http` | services, repositories and models never import `fastapi` or `starlette` |
| `sqlalchemy-only-in-repositories` | controllers, services, repository contracts, models, schemas, ports and `general` never import `sqlalchemy` or `alembic` |
| `services-use-repository-contracts` | only a module's `module.py` picks an implementation (`in_memory` or `sql`) |

```bash
uv run lint-imports
```

`tests/test_architecture.py` runs the same contracts, so `pytest` fails too when a boundary breaks.

## Layout of a feature module

```text
src/app/shopping/
  module.py              ShoppingModule: binds every component, lists the controllers
  items/                 the catalog
    controller.py        ItemController: routes only
    service.py           ItemService: business rules, raises domain errors
    repository.py        ItemRepository: the storage contract (ABC)
    in_memory.py         InMemoryItemRepository: used when DATABASE_URL is not set
    sql.py               CatalogItemRow (the table) + SqlItemRepository: PostgreSQL
    model.py             Item: the entity (a dataclass, no SQLAlchemy)
    schemas.py           pydantic request and response models
  basket/
    controller.py  service.py  repository.py  in_memory.py  sql.py  model.py  schemas.py
    ports.py             CheckoutListener port + NoCheckoutListener default
```

Subdomains of the same module may use each other's services directly: the basket takes prices from
`ItemService`. Other modules are reached only through ports.

## Dependency injection

`app.core.di.Container` injects by constructor type hint. Every component is a singleton:

```python
class BasketService:
    def __init__(
        self, repository: BasketRepository, catalog: ItemService, checkout_listener: CheckoutListener
    ): ...


container.bind(BasketService)  # concrete class as itself
container.bind(CheckoutListener, NoCheckoutListener)  # abstraction -> implementation (a port default)
bind_repository(container, BasketRepository, sql=SqlBasketRepository, in_memory=InMemoryBasketRepository)
```

`bind_repository` picks the SQL implementation when `create_app` has bound a `Database`, which it does when
`DATABASE_URL` is set. Otherwise it picks the in-memory one.

- **Overriding.** A later binding replaces an earlier one. `MODULES` in `app/main.py` is configured in order,
  with `general` last. `create_app(overrides=...)` applies its bindings after every module. The tests use it to
  install a fake clock.
- **Fails at startup.** `create_app` resolves every controller, and so the whole graph, before the server
  starts. A missing binding, a cycle or an invalid setting stops the boot with the chain that caused it.
- **Cycles.** Inject `Lazy[X]` on one side. `BasketShoppingList` takes `Lazy[BasketService]` to break
  BasketService → CheckoutListener → TodoItemService → ShoppingList → BasketService.

The container is about 100 lines with no dependencies. To replace it, `dishka` and `dependency-injector` are
the established libraries. Either one changes `module.py` files and `main.py`, not the layers.

## Controllers

Controllers are components too. Route methods are marked with `@get`, `@post`, `@put` and `@delete` from
`app.core.web`. Everything else is plain FastAPI: path and query parameters, bodies, `Depends`, `status_code`.

```python
class TodoListController(Controller):
    prefix = "/todos/lists"

    def __init__(self, lists: TodoListService) -> None:
        self._lists = lists

    @get("/{list_id}")
    async def find(self, list_id: UUID, principal: CurrentPrincipal) -> TodoListResponse:
        return TodoListResponse.model_validate(await self._lists.get(principal.user_id, list_id))
```

Services raise `app.core.errors` (`NotFoundError`, `ConflictError`, `BadRequestError`, ...). A single
exception handler maps them to `{"detail": ...}` with the right status. Request validation errors are
FastAPI's usual 422.

## Security

**Deny by default.** A route must take `CurrentPrincipal` (any logged-in user) or `AdminPrincipal` (the
`admin` role), or be marked `@public`. `ensure_secured` checks every route when the app is built. A route that
does neither stops the boot, so a new controller cannot be exposed by accident.

| Token | Format | Lifetime | Stored | Purpose |
| --- | --- | --- | --- | --- |
| Access | JWT, HS256, claims `sub`, `roles`, `iss`, `iat`, `exp` | 15 min (`JWT_ACCESS_TTL_SECONDS`) | nowhere | `Authorization: Bearer` on each request |
| Refresh | random, opaque | 30 days (`REFRESH_TOKEN_TTL_SECONDS`) | SHA-256 hash only | exchanged once at `/auth/refresh` for a new pair |

- **Stateless requests.** Verifying an access token needs only the key, with no database call.
- **Rotation and reuse detection.** Each refresh token works once. Replaying a spent one revokes every token
  from that login, on the assumption it was stolen. The user's other logins are unaffected.
- **Logout** revokes that login's refresh tokens. The access token keeps working until it expires.
- **Ownership.** Lists, items and baskets belong to the caller. Another user's list answers 404, not 403, so
  its existence is not revealed.
- **Passwords** are hashed with Argon2. An unknown email takes as long as a wrong password.

### Configuration

Every setting is optional at boot. A missing setting disables only the feature that needs it, and there are
no default keys. A value that is set but invalid stops the boot.

| Variable | Without it | Invalid when |
| --- | --- | --- |
| `DATABASE_URL` | the app boots with a warning and keeps data in memory | not `postgresql+asyncpg://...` (the message never includes the URL) |
| `DATABASE_POOL_SIZE` | 5 | not a positive integer |
| `JWT_SECRET` | the app boots with a warning; login and protected routes answer 503 (fail closed); public routes work | shorter than 32 bytes |
| `ADMIN_EMAIL` + `ADMIN_PASSWORD` | no admin account, so nobody can change the catalog | only one is set, or the password has fewer than 12 characters |
| `JWT_ACCESS_TTL_SECONDS` | 900 | not a positive integer |
| `REFRESH_TOKEN_TTL_SECONDS` | 2592000 (30 days) | not a positive integer |

At startup, the admin account is created, or an existing account with that email gets the `admin` role.

## Persistence

With `DATABASE_URL` set, repositories use PostgreSQL through SQLAlchemy 2 async and asyncpg. Without it they
keep data in dicts, which is lost on restart and **not shared between uvicorn workers**. Services depend only
on the repository ABCs, so they don't change between the two.

- **Tables** are declared next to their repository, in each subdomain's `sql.py` (for example `TodoListRow`),
  on `app.core.database.Base`. Entities stay plain dataclasses, and each `sql.py` maps rows to entities and
  back.
- **Transactions.** Each repository call runs in its own transaction (`Database.transaction()`), so it is
  atomic, like the in-memory version. Writes that span calls, such as a todo plus the basket it fills, are not
  one transaction.
- **Errors.** A unique violation becomes `DuplicateError` (409). A lost optimistic-locking write becomes
  `ConcurrentModificationError`, which is retried and then answers 409. Any other database error is a
  generic 500.
- **Concurrency lives in the data**, not in locks:
  - `baskets.version` with a conditional `UPDATE ... WHERE version = :read` is the optimistic lock. Basket
    operations run in `retry_on_conflict`, so concurrent adds are not lost.
  - A partial unique index allows one *open* basket per owner.
  - A unique `(owner_id, name)` constraint on `todo_lists` keeps the `Inbox` single when two checkouts race.
    It also means list names are unique per user, in both storages.
  - `refresh_tokens.used` is flipped by a conditional `UPDATE`, so a refresh token works exactly once.
- **The basket is one aggregate**, so its items are a JSONB column on `baskets`: one row, one version, one
  write.

### Migrations (Alembic)

The app never changes the schema itself. Run the migrations before starting it:

```bash
uv run alembic upgrade head                                  # uses DATABASE_URL
uv run alembic revision --autogenerate -m "add due dates"    # after changing a table in some sql.py
uv run alembic upgrade head --sql                            # print the SQL instead of running it
```

`migrations/env.py` imports `app.main`, so every module's tables are registered. Autogenerated migrations
reference only SQLAlchemy types, never the app's. `tests/test_persistence.py` runs `alembic check`, so a model
change without a migration fails the tests.

## Code quality

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy                 # strict
uv run lint-imports         # module boundaries
uv run pytest               # needs Docker running (Testcontainers)
```

CI (`.github/workflows/fastapi-backend.yml`) runs these on Python 3.12 and 3.14.

- **API tests** drive the real app over HTTP, with only the clock faked. Each one runs twice: on the in-memory
  repositories, and on PostgreSQL 17 started by Testcontainers. Postgres runs once per session, is migrated
  with Alembic, and every table is emptied before each test. They also show that `todos` and `shopping` each
  run without the other. If Docker is not running, the PostgreSQL tests fail instead of being skipped.
- **`test_persistence.py`** checks that the migrations match the models. It also covers concurrency against
  real PostgreSQL: concurrent adds to one basket are all kept, and concurrent first visits open one basket
  and create one Inbox. It also checks that an unusable `DATABASE_URL` stops the boot.
- **Unit tests** cover the container, the retry and basket pricing.

## API

| Method | Path | Access | Result |
| --- | --- | --- | --- |
| GET | `/health` | public | Health check |
| POST | `/api/auth/register` | public | `{ "email", "password" }` (12–128 characters) → 201 user |
| POST | `/api/auth/login` | public | `{ "email", "password" }` → `{ access_token, refresh_token, token_type, expires_in }` |
| POST | `/api/auth/refresh` | public | `{ "refresh_token" }` → a new pair |
| POST | `/api/auth/logout` | public | `{ "refresh_token" }` → 204 |
| GET | `/api/auth/me` | user | The caller |
| GET | `/api/todos/lists` | user | The caller's lists |
| POST | `/api/todos/lists` | user | Create from `{ "name", "description" }` (409 if the caller already has a list with that name) |
| GET / PUT | `/api/todos/lists/{list_id}` | owner | Get, or replace `{ "name", "description" }` |
| GET | `/api/todos/lists/{list_id}/items` | owner | Items in a list |
| POST | `/api/todos/lists/{list_id}/items` | owner | Create from `{ "title", "description", "tags"?, "quantity"? }` |
| GET / PUT / DELETE | `/api/todos/lists/{list_id}/items/{item_id}` | owner | Get, replace `{ "title", "description", "completed" }`, or delete |
| GET | `/api/shopping/items` | public | The catalog |
| GET | `/api/shopping/items/{item_id}` | public | A catalog item |
| POST | `/api/shopping/items` | admin | Create from `{ "name", "unit_price_cents" }` (409 if the name exists) |
| PUT | `/api/shopping/items/{item_id}` | admin | Reprice from `{ "unit_price_cents" }` |
| DELETE | `/api/shopping/items/{item_id}` | admin | Remove from the catalog |
| GET | `/api/shopping/basket` | user | The caller's open basket, created on first use |
| POST | `/api/shopping/basket/items` | user | Add `{ "name", "quantity"?, "unit_price_cents"? }`; without a price, the catalog price (0 if unknown) |
| DELETE | `/api/shopping/basket/items/{name}` | user | Remove an item |
| POST | `/api/shopping/basket/checkout` | user | Check out; the basket becomes an order |
| GET | `/api/shopping/basket/orders` | user | The caller's past orders |

Descriptions are trimmed, must have 1 to 2000 characters, and get `Processed at: <UTC timestamp>` appended.
Tags are trimmed, lower-cased and deduplicated. Catalog and basket item names compare ignoring case and
repeated spaces. Prices are integer cents.

## Adding a module

1. Create `src/app/<name>/` with subdomain packages, each with `controller.py`, `service.py`,
   `repository.py`, `in_memory.py`, `sql.py`, `model.py` and `schemas.py`, plus a `module.py` holding a
   `Module` subclass that binds its repositories with `bind_repository`.
2. Run `uv run alembic revision --autogenerate -m "add <name>"` and review the migration.
3. If it needs another feature module, declare a port with a no-op default, and bind an adapter in `general`.
4. Add the module to `MODULES` in `app/main.py`.
5. Add it to the `module-layers` contract in `pyproject.toml`, independent of the other feature modules
   (`app.todos | app.shopping | app.<name>`), and add its subdomains to `subdomain-layers`.
