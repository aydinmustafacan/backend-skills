---
name: spring-graalpy-architecture
description: Architecture and how-to for the spring-boot-graalpy project, a Spring Boot app whose business logic is Python run by GraalPy, split into Gradle modules (core, users, todos, shopping, general) with Python DI, controller/service/repository layers, ports and adapters, and MongoDB persistence. Use it when adding or changing a feature module, endpoint, entity, repository, index, port or adapter; when two modules need to talk to each other; when touching PythonRuntime, the DocumentStore port, warm-up or the context pool; or when explaining how a request flows through the app.
---

# spring-boot-graalpy architecture

## The request path

```
HTTP /api/todos/1  (Authorization: Bearer <JWT>)
 -> Spring Security              security module: 3 filter chains; validates the JWT (sig, exp, iss, aud), 401 if
                                 missing/invalid (except @public routes); puts the verified claims on the request
 -> PythonController.java        catch-all: strips /api, forwards (method, path, query, body, claims)
 -> PythonRuntime.handle         borrows one context from the pool (503 if none frees up in time)
 -> Application.handle (Python)  core/application.py
 -> Router.dispatch              core/web.py: matches @get/@post... routes, builds Request
 -> RoutePolicy                  security.JwtRoutePolicy: claims -> Principal; enforces @public/@requires
                                 (deny-by-default; 401/403)
 -> TodoController.find          parses input, calls ONE service method
 -> TodoService.get              rules; raises NotFoundError / ValidationError / ConflictError
 -> TodoRepository.find          entity <-> document mapping (core/db.py)
 -> DocumentStore                core/store.py: HostDocumentStore -> DocumentStore.java -> MongoDocumentStore
<- (status, json)                domain errors mapped in web.ERROR_STATUS (400/404/409), handler result -> JSON
```

Java never sees business types. The only things that cross the Java/Python boundary are strings,
`(status, body)` tuples, and the `DocumentStore` / `Classpath` host objects.

## Boot sequence (PythonRuntime constructor, before Tomcat accepts traffic)

For each of `python.pool.size` contexts, in parallel:

1. Evaluate `bootstrap.py`, which appends a `ClasspathImporter` to `sys.meta_path` (`a.b` -> `python/a/b.py`
   or `python/a/b/__init__.py` on the Java classpath).
2. `boot(classpath, None)` builds a throwaway app on an `InMemoryStore`, and Java replays every module's
   `WARMUP` requests `python.warmup.rounds` times.
3. `boot(classpath, mongoStore)` builds the real app on the same, now warm, code.

`Application.from_modules` imports `<name>.module` for every `META-INF/graalpy-module` marker, orders the
modules by `DEPENDS`, creates their `INDEXES`, runs each `configure(container)` (dependencies first, so later
modules can rebind ports), then resolves and registers `CONTROLLERS`.

With `python.store=memory` there is no Java store, so the pool is forced to one context: a dict lives in one
context only.

## The module contract (`python/<name>/module.py`)

```python
DEPENDS = ("core", "security")                        # configured before this module
def configure(container): container.bind(X).bind(Port, DefaultImpl)
CONTROLLERS = (XController,)                          # resolved from the container
WARMUP = (("POST", "/x", {"a": 1}), ("GET", "/x", None))   # must work on an EMPTY in-memory store
INDEXES = (("xs", {"field": 1}, {"unique": True, "partial": {"status": "open"}}),)
```

## Recipes

Code templates for each recipe are in [references/templates.md](references/templates.md).

### Add an endpoint
1. Add a method to the module's controller with `@get/@post/@put/@delete(path)`. The path is relative to the
   class `prefix`, and placeholders look like `{id}`.
1. Secure it (routes are deny-by-default): `@requires(scopes=("<module>:read",))` or `("<module>:write",)`,
   `roles=("admin",)` for admin-only, or `@public` if anonymous callers may use it. If the route touches a
   user's data, check ownership: `Principal.of(request).require_owner(owner_id)` for an owner in the path, or
   pass `owner_id=Principal.of(request).owner_scope()` to an id lookup so someone else's entity is a 404.
2. Read input with `request.int_param`, `request.int_query`, `request.json(*required)`,
   `request.int_field` or `request.float_field`. These raise `ValidationError` (400) on bad input.
3. Return the entity, list or dict (200), `created(x)` (201), or `no_content()` (204).
4. Put the logic in a service method. If the method mutates a versioned entity, decorate it with
   `@retry_on_conflict()`.
5. Add a sample request to `WARMUP`, and cover the endpoint in `application/src/test/.../ApplicationTest.java`.

### Add an entity
1. Write a `@dataclass` in `models.py` with `id: int | None = None` as the last field. Field types must be
   decodable: dataclass, `list[X]`, `X | None`, `int`, `float`, `str`, `bool`.
2. Write `class XRepository(Repository[X])` with `collection = "xs"`, plus queries built on
   `find_all(**equality_criteria)`.
3. Bind it in `configure`, and declare `INDEXES` for every field you query by or that must be unique.
4. If several requests may modify the same entity at once, add `version: int = 0`.

### Add a feature module
Follow the checklist in [references/templates.md](references/templates.md#new-module-checklist). It covers
Gradle files, the marker file, the package skeleton and the `application` dependency. A feature module depends only
on `security` (which brings `core`); give every route `@requires(...)` or `@public`.

### Grow a module into subdomains
Use this when a flat module gets a second aggregate, or files get long. `shopping` is the reference.
1. Create `python/<module>/<subdomain>/` with `__init__.py`, and `models/`, `repositories/`, `services/`
   and `controllers/` (plus `ports/` if needed). Each directory gets an `__init__.py`.
2. Use one class per file, named after the class: `services/item_service.py` holds `ItemService`.
   Import with full paths, e.g. `from shopping.items.services.item_service import ItemService`.
3. Give the subdomain a `wiring.py` with `configure(container)`, `CONTROLLERS`, `INDEXES` and `WARMUP`.
4. Add it to `SUBDOMAINS` in the module's `module.py`, which only combines the subdomains (see
   `shopping/module.py`).
5. Subdomains of one module may inject each other's services directly (`BasketService` takes `ItemService`).
   Anything outside the module still goes through a port.

When moving code, update every import in other modules too: `general/adapters.py` imports
`shopping.basket.*` by full path.

### Let two modules talk (ports and adapters)
Never import module B from module A. Instead:
1. In A's `ports.py`, declare an ABC that describes what A needs, in A's own terms, plus a no-op default.
   Inject it into A's service, and bind `container.bind(Port, NoOpDefault)` in A's `configure`.
2. In `general/adapters.py` (or a new composing module that depends on both), implement A's port using B's
   service.
3. Rebind it in that composing module's `configure`: `container.bind(PortOfA, AdapterUsingB)`. The composing
   module must list A and B in `DEPENDS` and depend on them in Gradle with `implementation(project(...))`.
4. If adapters in both directions create a constructor cycle, inject `Lazy[Service]` on one side and call
   `.get()` at use time.

The two existing examples in `general` are `BasketShoppingList` (todos -> baskets) and
`TodoCheckoutListener` (baskets -> todos).

### Handle concurrency
Requests run in parallel across contexts, so never rely on read-then-write in Python:
- **Uniqueness:** add a unique index in `INDEXES`, catch `DuplicateKeyError` in the service, and raise a
  meaningful `ConflictError`. Keep a pre-check only for a friendlier message.
- **Find-or-create:** handle the race with a partial unique index plus `except DuplicateKeyError: re-find`
  (see `BasketService.open_basket`).
- **Read-modify-write:** add a `version` field and `@retry_on_conflict()`. The method must re-read inside
  itself, because each retry starts over.
- **Multi-entity writes** (checkout, then create a todo) are not atomic; say so explicitly if it matters.

### Change persistence capabilities
To add an operation to the `DocumentStore` port, change all four implementations together:
1. `DocumentStore.java`: add the method with `@HostAccess.Export`, using JSON strings in and out.
2. `MongoDocumentStore.java`: implement it, and return status strings instead of throwing for expected
   outcomes.
3. `core/store.py`: add it to `DocumentStore` (ABC) and `HostDocumentStore`.
4. `core/store.py`: add it to `InMemoryStore` with the same semantics as MongoDB.

## Things that look harmless but break the app

| Mistake | Effect |
|---|---|
| Controller method named `get`/`post`/`put`/`delete` | Every later `@get(...)` in that class calls the method, not the decorator |
| Service method named `list`, followed by `-> list[X]` in the same class | `TypeError` at import, so boot fails |
| `__init__` parameter without a type hint | `DependencyError` at boot |
| `container.bind` after something was resolved | `DependencyError: bindings are closed` |
| Module-level cache or counter in Python | Each context has its own copy, so data silently diverges |
| `WARMUP` request that needs existing data | Only exercises the error path; harmless but wasted warm-up |
| Raising `HttpError`-like status codes in a service | Not supported: raise `core.errors` types, add a mapping in `web.ERROR_STATUS` if needed |
| Importing a feature module from another one | Works at runtime (one classpath), but breaks the independence the design depends on |
| New package directory without `__init__.py` | `ModuleNotFoundError` at boot: the import hook has no namespace packages |
| New Python file without running tests | Nothing compiles Python: run `./gradlew :application:test` |

## Verify

```bash
./gradlew build            # Docker needed: ApplicationTest uses a MongoDB Testcontainer
```

`ApplicationTest` covers the adapter flows, domain error statuses, the unique-index and partial-index races,
and 40 parallel writes to one basket. `InMemoryStoreTest` covers `python.store=memory`. Add a test for each
new behaviour in the same style: real HTTP through `Http`, with assertions on status and body.
