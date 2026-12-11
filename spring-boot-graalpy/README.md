# spring-boot-graalpy

Spring Boot 4 on Java 17, 21 or 25 with the business logic written in Python and run by GraalPy.
Java only boots the Python app, warms it up and forwards `/api/**` requests to it.

```
docker run -d -p 27017:27017 mongo:8           # or run with --python.store=memory (no database)
./gradlew build                                # compile + integration tests (Testcontainers: needs Docker)
./gradlew :application:bootRun                         # generates throwaway dev keys into build/
TOKEN=$(./gradlew -q :security:devToken --args="1 'users:write todos:read todos:write' admin")
curl -X POST localhost:8080/api/users -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"name":"Ada","email":"ada@example.com"}'
```

CI: `.github/workflows/spring-boot-graalpy.yml` (repository root) builds and tests on Java 17, 21 and 25 for every
push and PR, then smoke-tests each fat jar on a stock JDK.

### Java 17, 21 and 25

No GraalPy release runs on both 17 and 25 (24.x+ needs Java 21+; 23.1 uses an `Unsafe` method JDK 22 removed), so
there are two builds, picked with `-PjavaVersion` (default 25):

```
./gradlew build                     # GraalPy 25.6, Python 3.12 -> application-0.1.0.jar, runs on Java 21 and 25
./gradlew build -PjavaVersion=17    # GraalPy 23.1, Python 3.10 -> application-0.1.0-java17.jar, Java 17 only
```

Both are pure JVM, with no native code. The Python code targets both 3.10 and 3.12. GraalPy 23.1's `struct` is a C
module, so the Java 17 build swaps in a pure-Python one at boot (`core/compat/struct.py`, integer and bytes
formats), which keeps `base64` and `secrets` working. Each jar refuses to start on the wrong Java with a clear
message.

## Modules

| Gradle module    | Depends on                              | Contains |
|------------------|-----------------------------------------|----------|
| `core`           | GraalPy (`api`)                         | `PythonRuntime.java` + `DocumentStore.java` port; Python framework: DI, routing, repositories, store, domain errors |
| `security`       | `api(project(":core"))`, Spring Security | JWT filter chains in Java; `@public` / `@requires` / ownership in Python |
| `users`          | `api(project(":security"))`             | users controller / service / repository |
| `todos`          | `api(project(":security"))`             | todos + `ShoppingList` port |
| `shopping`       | `api(project(":security"))`             | subdomains `items` (catalog) and `basket` (+ `CheckoutListener` port) |
| `general`        | `implementation` todos, shopping        | adapters binding each port to the other module's service |
| `crypto`         | `api(project(":security"))`, Bouncy Castle | `cryptography`-like Python API on JCA + Bouncy Castle (no native code); demo endpoints `/crypto/...` |
| `application`    | core; feature modules `runtimeOnly`     | Spring Boot main, one catch-all controller, `MongoDocumentStore` |

`todos` and `shopping` never import each other. Each declares a port (abstract class) with a no-op default;
`general` is configured after both and rebinds the ports to adapters:

- `BasketShoppingList` (todos -> baskets): a todo tagged `shopping` adds its item to the owner's basket.
- `TodoCheckoutListener` (baskets -> todos): a checkout creates a "Pick up order" todo.

## Growing a module: subdomains

`users` and `todos` are small and flat (`models.py`, `repository.py`, `service.py`, `controller.py`).
`shopping` shows the layout for a module that grows: one sub-package per subdomain, each with a directory per
layer and one file per class:

```
python/shopping/
  module.py                  # DEPENDS + combines SUBDOMAINS (configure, CONTROLLERS, INDEXES, WARMUP)
  items/                     # one subdomain: the product catalog
    wiring.py                # configure(container), CONTROLLERS, INDEXES, WARMUP for this subdomain
    models/item.py
    repositories/item_repository.py
    services/item_service.py
    controllers/item_controller.py
  basket/                    # another subdomain: same layout, plus ports/
    wiring.py
    models/basket.py
    repositories/basket_repository.py
    services/basket_service.py
    controllers/basket_controller.py
    ports/checkout_listener.py
```

Subdomains of one module may call each other's services directly (the basket takes catalog prices from
`ItemService`); other modules are only reached through ports. Every package directory needs an `__init__.py`.

## How Python is loaded

Each module jar holds `python/<name>/…` plus a `META-INF/graalpy-module` marker. `core/…/python/bootstrap.py`
installs an import hook that reads `.py` files from the Java classpath, then `core.application` imports every
`<name>.module`, orders them by `DEPENDS`, calls `configure(container)` and registers `CONTROLLERS`.

A module's `module.py`:

```python
DEPENDS = ("core",)
def configure(container): container.bind(TodoRepository).bind(TodoService).bind(TodoController)
CONTROLLERS = (TodoController,)
WARMUP = (("GET", "/todos", None),)   # replayed at boot on a throwaway in-memory app
INDEXES = (("todos", {"owner_id": 1}, {}),)  # created at boot
```

Constructor injection is by type hint (`def __init__(self, todos: TodoRepository, shopping_list: ShoppingList)`);
inject `Lazy[X]` to break a cycle. Services raise `NotFoundError` / `ValidationError` / `ConflictError`,
which the router maps to 404 / 400 / 409.

## Persistence

```
controller -> service -> repository (Python)
                           -> DocumentStore port (core/store.py)
                                |- InMemoryStore       python.store=memory: a dict, one context
                                '- HostDocumentStore -> DocumentStore.java -> MongoDocumentStore (one MongoClient)
```

Python keeps no state, so `python.pool.size` contexts (default 4) serve requests in parallel, all sharing one
`MongoDocumentStore` and its connection pool. Documents cross the Java boundary as JSON; ids are integers from a
`counters` collection. With `python.store=memory` the pool is forced to one context, since a dict lives in one.

Concurrency is handled in the data, not by a lock:
- unique indexes (`users.email`; one *open* basket per owner via a partial index) -> `DuplicateKeyError` -> 409
- entities with a `version` field (Basket) get optimistic locking; services mark read-modify-write methods
  `@retry_on_conflict()` (jittered backoff), exhausted retries -> 409
- checkout and its "Pick up order" todo are two separate writes (no transaction): if the second fails, the
  order exists without its todo. An outbox is the next step if that matters.

Warm-up never touches MongoDB: each context replays the `WARMUP` requests on a throwaway in-memory app, then
builds the real one (same code, so it is warm). `python.warmup.rounds` (default 30); contexts warm in parallel.
`-Dpython.jit=true` enables the JIT on a GraalVM JDK.

## Adding a module

Create `<name>/build.gradle.kts` with `api(project(":core"))`, put the package in
`src/main/resources/python/<name>/` with a `module.py`, add `META-INF/graalpy-module` containing `<name>`,
`include("<name>")` in `settings.gradle.kts`, and add `runtimeOnly(project(":<name>"))` to `application`.

## Java libraries instead of native Python packages

GraalPy on a stock JDK runs pure Python only: C-extension packages such as `cryptography` cannot ship in the
fat jar. The `crypto` module shows the replacement pattern. `JavaCrypto.java` exposes JCA (AES-GCM,
ChaCha20-Poly1305, AES-CBC, Ed25519, HKDF) and Bouncy Castle (Argon2id) as `@HostAccess.Export` static methods,
and `python/crypto/` wraps them in the same API as `cryptography` / `argon2-cffi`:

```python
from crypto.fernet import Fernet               # instead of cryptography.fernet
from crypto.aead import AESGCM                 # instead of cryptography.hazmat.primitives.ciphers.aead
from crypto.ed25519 import Ed25519PrivateKey
from crypto.passwords import PasswordHasher    # instead of argon2.PasswordHasher
```

Python may only `java.type(...)` the classes some module lists in `META-INF/graalpy-host-classes`, and only
their exported members, so the host-access sandbox stays closed. Outputs are byte-compatible with the CPython
libraries: `GET /api/crypto/self-test` checks known answers generated by them.

### Keys and configuration

Python reads configuration through `core.Settings`, backed by Spring's `Environment`, so every context sees
the same values. Like `cryptography`, the crypto library itself needs no keys. The app's own keys are optional
settings that `CryptoConfig` validates at boot: when one is missing, only the feature that needs it answers
503 (`/crypto/encrypt|decrypt|rotate`, `/crypto/sign`). When one is malformed, the app does not start. There
are no default keys: a generated one would differ per Python context and per restart, and a built-in one would
be public. Keys never come from, or go out in, a request.

```bash
./gradlew -q :crypto:generateKeys     # prints CRYPTO_FERNET_KEYS=..., CRYPTO_SIGNING_PRIVATE_KEY=...
CRYPTO_FERNET_KEYS=... CRYPTO_SIGNING_PRIVATE_KEY=... java -jar application/build/libs/application-0.1.0.jar
```

- **Rotating Fernet keys:** put the new key first in `CRYPTO_FERNET_KEYS` and keep the old ones after it. New
  tokens use the first key, and any listed key decrypts. `POST /api/crypto/rotate` re-encrypts a stored token;
  remove an old key once no stored token needs it.
- **Rotating the signing key:** set the new private key, and move the old *public* key to
  `CRYPTO_SIGNING_PREVIOUS_PUBLIC_KEYS`. Signatures carry a `key_id`; `GET /api/crypto/signing-keys` publishes
  the public keys.
- **Optional settings:** `crypto.fernet.ttl-seconds`, `crypto.passwords.memory-kib|iterations|parallelism`
  (the minimum is OWASP's 19 MiB / 2 passes). `passwords/verify` returns `needs_rehash` when a stored hash uses
  an older cost.

`bootRun` uses throwaway keys the build generates into `crypto/build/dev-crypto/` (`:crypto:generateDevKeys`;
never committed, `clean` replaces them). The tests use fixed keys from
`src/test/resources/config/application.properties`. Neither is in the jar.

## Security: Java authenticates, Python authorizes

The `security` module puts Spring Security (OAuth2 resource server) in front of the Python app with three
stateless filter chains, the first two validating the bearer JWT (signature, `exp`, `iss`, `aud`):

| Order | Matches | Rule |
|---|---|---|
| 1 | routes Python marks `@public` | anonymous allowed; a token that is sent must be valid |
| 2 | every other `/api/**` | valid JWT required, else 401 before Python runs |
| 3 | anything else | denied |

Java hands the verified claims to Python, where `security.JwtRoutePolicy` (bound over core's open `RoutePolicy`)
enforces each route, deny-by-default:

```python
@public                                                   # catalog browsing
@get()
def list_items(self, request): ...

@requires(scopes=("shopping:write",), roles=("admin",))   # all scopes, any role
@post()
def create(self, request): ...

@requires(scopes=("shopping:read",))
@get()
def open_basket(self, request):
    Principal.of(request).require_owner(request.int_param("owner_id"))   # 403 unless own or admin
```

Ownership: the token's `sub` is the user id (users own their todos, baskets and profile); the `admin` role may act
on anyone's. Someone else's todo looks like a 404. Warm-up requests run as an internal principal that only Python
can create.

Configure the issuer with standard Spring Boot properties, typically:

```
SPRING_SECURITY_OAUTH2_RESOURCESERVER_JWT_ISSUERURI=https://login.example.com/realms/app   # keys + iss via discovery
SPRING_SECURITY_OAUTH2_RESOURCESERVER_JWT_AUDIENCES=graalpy-api
```

or a fixed key (`..._JWT_PUBLICKEYLOCATION` / `..._JWT_JWKSETURI`) plus `SECURITY_JWT_ISSUER` to check `iss`.
Claim names are settings (`security.jwt.roles-claim`, e.g. `realm_access.roles` for Keycloak, `cognito:groups`;
`security.jwt.user-id-claim`; `security.admin-role`). Without any issuer the app still starts and serves public
routes, but rejects every token (fail closed, with a warning in the log). `bootRun` trusts a dev key pair the build
generates into `security/build/dev-jwt/` (never committed, never in the jar; `clean` replaces it); mint tokens with
`./gradlew -q :security:devToken`. Tests get their own generated pair the same way.
