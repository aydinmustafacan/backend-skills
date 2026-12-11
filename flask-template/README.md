# Flask To-Do API

A sample to-do API with Spring Boot-style layering: controllers, services and repositories
are classes that receive their dependencies through their constructors, and the database
can be swapped by changing one environment variable. Users own their lists, and every route
except sign-up and session handling requires a token.

## Quick start

```bash
uv sync
export JWT_SECRET=$(openssl rand -hex 32)
uv run flask --app todo_app.main run --port 8000
```

```bash
API=localhost:8000/api/v1
CREDENTIALS='{"email": "me@example.com", "password": "correct-horse-battery"}'

curl -X POST $API/auth/register -H 'Content-Type: application/json' -d "$CREDENTIALS"
curl -X POST $API/auth/login -H 'Content-Type: application/json' -d "$CREDENTIALS"

curl -X POST $API/lists -H "Authorization: Bearer <access_token>" \
  -H 'Content-Type: application/json' -d '{"name": "Groceries"}'
```

## Architecture

```
HTTP -> AuthenticationFilter -> Controller (Blueprint) -> Service -> Repository (Protocol) -> SQL or Mongo
```

| Layer | Location | Responsibility |
| --- | --- | --- |
| Composition root | `src/todo_app/main.py` | Builds the object graph by hand |
| Controllers | `src/todo_app/controllers/` | HTTP only. Each one *is* a `Blueprint` subclass |
| Security | `src/todo_app/security/` | The request filter, security context, JWTs and password hashing |
| Services | `src/todo_app/services/` | Business rules. Depend only on repository protocols |
| Repositories | `src/todo_app/repositories/` | `protocols.py` holds the contracts; `sql/` and `mongo/` implement them |
| Domain | `src/todo_app/domain/` | Entities and errors, with no framework imports |

Dependencies are wired in one place, so reading `build_app` shows the whole graph:

```python
access_tokens = JwtAccessTokens(secret=settings.jwt_secret, ttl=settings.access_token_ttl)
security_context = SecurityContext()

user_service = UserService(database.users, Argon2PasswordHasher())
token_service = TokenService(database.refresh_tokens, access_tokens, settings.refresh_token_ttl)
todo_list_service = TodoListService(database.todo_lists)
todo_item_service = TodoItemService(database.todo_items, database.todo_lists)

app.before_request(AuthenticationFilter(access_tokens, security_context, PUBLIC_ENDPOINTS))
app.register_blueprint(AuthController(user_service, token_service))
app.register_blueprint(TodoListController(todo_list_service, security_context))
```

## Authentication

`AuthenticationFilter` runs before every request, like a Spring `OncePerRequestFilter`. It
denies by default: a route is protected unless its endpoint is in `PUBLIC_ENDPOINTS` in
`main.py`, so new controllers are secure without any annotation. It stores the user id in
`SecurityContext`, which controllers receive through their constructors. Controllers pass
that id to services as `owner_id`, so services stay free of Flask.

| Token | Format | Lifetime | Stored | Purpose |
| --- | --- | --- | --- | --- |
| Access | Signed JWT (HS256) | 15 minutes | Nowhere | Sent as `Authorization: Bearer` on each request |
| Refresh | Random, opaque | 30 days | SHA-256 hash only | Exchanged for a new pair at `/auth/refresh` |

- **Stateless requests:** the filter verifies the JWT signature with no database call, so
  any number of instances can authenticate requests independently.
- **Rotation:** each refresh token works once and is replaced on use.
- **Reuse detection:** replaying a spent token revokes every token from that login, on the
  assumption it was stolen. The user's other devices are unaffected. A client that retries a
  refresh after losing the response triggers this too, and has to log in again.
- **Logout** revokes the refresh tokens for that login. The current access token keeps
  working until it expires, which is the cost of not checking a database on each request.
- **Isolation:** another user's list or item returns 404 rather than 403, so its existence
  isn't revealed.
- **Passwords** are hashed with Argon2id. Login responses and timing are the same for an
  unknown email and a wrong password. Registration does reveal that an email is taken
  (409), which can only be avoided with an email verification flow.
- **Rate limiting** applies to each `/auth` route, per client address.

Changing `JWT_SECRET` invalidates access tokens only. Clients recover by refreshing, because
refresh tokens don't depend on it.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `JWT_SECRET` | none, required | Signing key, at least 32 characters. The app refuses to start without it |
| `DATABASE_URL` | `sqlite:///todo.db` | See [Switching databases](#switching-databases) |
| `ACCESS_TOKEN_TTL_SECONDS` | `900` | Access token lifetime |
| `REFRESH_TOKEN_TTL_SECONDS` | `2592000` | Refresh token lifetime |
| `AUTH_RATE_LIMIT` | `10 per minute` | Limit for each `/auth` route, per client address |
| `RATE_LIMIT_STORAGE_URL` | `memory://` | Where limit counters are kept. See [Running at scale](#running-at-scale) |
| `TRUSTED_PROXY_COUNT` | `0` | Number of proxies in front of the app |
| `AUTO_MIGRATE` | `true` | Whether startup runs `Database.initialize()` |

## Running at scale

Three settings need changing before running more than one process:

1. **Migrate once per release.** Workers that start together on a new schema race and crash.
   Set `AUTO_MIGRATE=false` on the workers and run this once, before they start:

   ```bash
   AUTO_MIGRATE=false uv run flask --app todo_app.main initialize-database
   ```

2. **Share the rate limit counters.** With `memory://`, each process counts separately, so
   the real limit is multiplied by the number of processes. Install `--extra redis` and set
   `RATE_LIMIT_STORAGE_URL=redis://host:6379`.

3. **Set `TRUSTED_PROXY_COUNT`** behind a load balancer. Otherwise every client appears to
   have the balancer's address and they all share one limit. Don't set it higher than the
   real number of proxies, or clients can spoof their address to dodge the limit.

Refresh tokens accumulate as they rotate, so schedule the cleanup, for example daily:

```bash
uv run flask --app todo_app.main purge-expired-tokens
```

## API

All routes are under `/api/v1`. Collection routes accept `?limit=` (1-200, default 50) and
`?offset=`. The `/auth` routes are public, and everything else requires a bearer token.

| Method | Path | Body |
| --- | --- | --- |
| `POST` | `/auth/register` | `{"email", "password"}` (12-128 characters) |
| `POST` | `/auth/login` | `{"email", "password"}` |
| `POST` | `/auth/refresh` | `{"refresh_token"}` |
| `POST` | `/auth/logout` | `{"refresh_token"}` |
| `GET` | `/users/me` | |
| `GET` | `/lists` | |
| `POST` | `/lists` | `{"name"}` |
| `GET` | `/lists/<list_id>` | |
| `PATCH` | `/lists/<list_id>` | `{"name"}` |
| `DELETE` | `/lists/<list_id>` (also deletes its items) | |
| `GET` | `/lists/<list_id>/items` | |
| `POST` | `/lists/<list_id>/items` | `{"title", "description"?}` |
| `GET` | `/lists/<list_id>/items/<item_id>` | |
| `PATCH` | `/lists/<list_id>/items/<item_id>` | any of `{"title", "description", "completed"}` |
| `DELETE` | `/lists/<list_id>/items/<item_id>` | |

Errors have the shape `{"error": {"code", "message", "details"?}}`.

## Switching databases

Install the driver and set `DATABASE_URL`. No code changes are needed.

| Database | Install | `DATABASE_URL` |
| --- | --- | --- |
| SQLite (default) | | `sqlite:///todo.db` |
| PostgreSQL | `uv sync --extra postgres` | `postgresql+psycopg://user:pass@host/todo` |
| MySQL | `uv sync --extra mysql` | `mysql+pymysql://user:pass@host/todo` |
| MongoDB | `uv sync --extra mongo` | `mongodb://host:27017/todo` (the database name is required) |

SQLite, PostgreSQL and MySQL share one SQLAlchemy Core implementation. MongoDB has its own.

To add another backend, implement the `Database` protocol, add a branch to
`repositories/factory.py`, and run the contract tests against it.

### Backend differences

- **Deleting a list** is atomic on SQL, through a foreign key cascade. MongoDB deletes the
  items and then the list as two operations, so a crash between them leaves an empty list.
- **Adding an item while its list is being deleted** returns 404 on SQL. MongoDB has no
  foreign keys, so this race can leave an orphaned item.
- **`sqlite:///:memory:`** gives each thread its own empty database, so use a file.
- **Lists from before users existed** are handled differently, as described below.

### Lists created before users existed

On SQL, migration `0002_users_and_auth` assigns them to a placeholder account,
`legacy-owner@example.invalid`, which can't log in. To hand them to a real user:

```sql
UPDATE todo_lists SET owner_id = '<user id>'
WHERE owner_id = '00000000-0000-0000-0000-000000000000';
```

MongoDB has no migration, so old lists have no `owner_id` and stay invisible to everyone
until you set one:

```js
db.todo_lists.updateMany({ owner_id: { $exists: false } }, { $set: { owner_id: "<user id>" } })
```

### Schema changes

SQL databases use Alembic migrations. At startup, `Database.initialize()` applies pending
revisions through `alembic upgrade head`, unless `AUTO_MIGRATE=false`. MongoDB creates its
indexes the same way.
The migration files live in `src/todo_app/migrations/versions/`.

To create and review a SQL schema change:

```bash
DATABASE_URL=sqlite:///todo.db uv run alembic revision --autogenerate -m "describe change"
DATABASE_URL=sqlite:///todo.db uv run alembic upgrade head
DATABASE_URL=sqlite:///todo.db uv run alembic current
```

Review and edit generated revisions before applying them. Set `DATABASE_URL` to the target SQL
database; the same commands work for PostgreSQL and MySQL with their drivers installed.

For a database created by an earlier version of this app, first back it up and verify that
its `todo_lists` and `todo_items` tables match the initial revision. Then run
`DATABASE_URL=... uv run alembic stamp 0001_initial` once. Stamping records the existing
schema without recreating tables. Start the app or run `alembic upgrade head` afterward.

## Development

```bash
uv sync --all-extras
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy
```

The `database` fixture runs the repository contract, API and auth tests against SQLite and
an in-memory Mongo. To add real servers, point `TEST_DATABASE_URLS` at disposable test
databases, because the tests leave their rows behind:

```bash
TEST_DATABASE_URLS="postgresql+psycopg://user:pass@localhost/todo_test,mysql+pymysql://user:pass@localhost/todo_test,mongodb://localhost:27017/todo_test" \
  uv run pytest
```
