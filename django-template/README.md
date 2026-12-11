# Django To-do API

A small to-do REST API, used as a reference for a layered, Spring Boot style
architecture in Django: controllers, services and repositories, connected by
constructor-based dependency injection.

Users own lists, lists own items, and each user can only reach their own data.

## Quick start

```bash
uv sync
cp .env.example .env        # then set DJANGO_SECRET_KEY
uv run python manage.py migrate
uv run python manage.py runserver
```

Open <http://127.0.0.1:8000/api/docs/> for Swagger UI. Register, log in, click
**Authorize**, paste the `access_token`, and try the endpoints.

```bash
uv run pytest               # all tests
uv run ruff check .         # lint
REPOSITORY_BACKEND=memory uv run pytest tests/api   # API suite on the other backend
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/v1/auth/register/` | Create an account |
| POST | `/api/v1/auth/login/` | Get a bearer token |
| GET | `/api/v1/auth/me/` | Current user |
| GET, POST | `/api/v1/lists/` | Your lists / create one |
| GET, PATCH, DELETE | `/api/v1/lists/{list_id}/` | One list |
| GET, POST | `/api/v1/lists/{list_id}/items/` | Its items / add one |
| GET, PATCH, DELETE | `/api/v1/lists/{list_id}/items/{item_id}/` | One item |

Errors always look like `{"error": {"code", "message", "details"?}}`.

## Architecture

```
HTTP -> urls.py -> Controller -> Service -> Repository (interface) <- Django ORM / in-memory / ...
                                    |
                                  Domain (entities + rules)
```

Dependencies only point inward. `tests/test_architecture.py` fails the build if the
domain or services import a framework, or if a controller reaches past its service.

| Layer | Spring equivalent | Responsibility | Must not |
| --- | --- | --- | --- |
| `controllers/` | `@RestController` | Parse the request, call a service, shape the response | Contain business logic or touch repositories |
| `serializers.py` | DTOs | Check request shape, format responses | Enforce business rules |
| `services/` | `@Service` | Use cases, ownership, orchestration | Know about HTTP or a specific database |
| `domain.py` | Domain objects | Plain dataclasses, invariants, domain errors | Import Django |
| `repositories/*_repository.py` | `Repository` interface or implementation | Persistence contracts and entity mapping | Put business rules in the database layer |
| `entities/` (to-dos), `models.py` (users) | `@Entity` (JPA) | ORM table definitions | Be imported outside Django repositories |
| `config/container.py` | `@Configuration` | Build and wire every object | |

### Project layout

The code is packaged **by feature first, then by layer**, so everything about to-dos
sits together and a feature can grow or move on its own.

```
config/                 Django project
  container.py          Composition root: all wiring, by hand
  settings.py  urls.py
core/                   Shared kernel
  exceptions.py         Base domain errors
  http/                 Base controller, error handler
users/  todos/          Feature packages
  domain.py             Plain domain objects
  models.py             Django model discovery (todos), user model (users)
  entities/             TodoList and TodoItem ORM models (todos)
  migrations/           Django migration history
  repositories/         *_repository.py per feature and backend
  services/             *_service.py per use case
  controllers/
  serializers.py  urls.py
tests/
  unit/                 Services with in-memory repositories: no DB, no HTTP
  contract/             One suite run against every repository implementation
  api/                  End to end
  test_architecture.py  Enforces the dependency rule
```

### Dependency injection

There is no DI framework and no reflection. `config/container.py` is the entry point:
it calls each constructor by hand, so that file is the dependency graph.

```python
todo_list_service = TodoListService(todo_list_repository=repositories.todo_lists)
todo_item_service = TodoItemService(
    todo_item_repository=repositories.todo_items,
    todo_list_service=todo_list_service,   # services can inject services
)
```

Controllers get their service through `as_view()` in `urls.py`, which Django forwards
to the constructor. Tests skip the container and pass whatever they need:

```python
service = TodoListService(InMemoryTodoListRepository(InMemoryTodoStore()))
```

## Swapping the database

**PostgreSQL or MySQL:** configuration only. Install the driver (`uv add "psycopg[binary]"`
or `uv add mysqlclient`), set `DATABASE_URL`, run `migrate`.

**MongoDB or anything else non-SQL:**

1. Implement `UserRepository`, `TodoListRepository` and `TodoItemRepository`.
2. Add a factory to `_REPOSITORY_BACKENDS` in `config/container.py`.
3. Add the backend to the contract suite and make it pass.
4. Set `REPOSITORY_BACKEND`.

Services and controllers don't change. The `memory` backend proves this: the same API
runs on it with no SQL database reachable, because auth tokens and password hashing
don't use the database either.

Two things to know for a non-SQL store:

- `manage.py runserver` and `migrate` still expect a working `DATABASES` entry.
  Keep the default SQLite setting for local use. A WSGI server such as gunicorn
  doesn't open a connection unless a repository does.
- The store has to honour the contract's guarantees itself: unique usernames, and
  deleting a list together with its items, atomically.

## Deliberately left out

- **Django admin:** it talks to the ORM directly, which would bypass the repository layer.
- **Token revocation:** tokens are stateless and expire after `AUTH_TOKEN_TTL_SECONDS`,
  so there is no logout. Changing `DJANGO_SECRET_KEY` invalidates all of them.
- **Transactions across repositories:** every use case currently does a single write.
  The first one that needs two should introduce a `UnitOfWork` interface.
- **Pagination and login rate limiting:** add these before real traffic.
