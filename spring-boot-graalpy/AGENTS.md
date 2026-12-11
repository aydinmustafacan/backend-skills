# AGENTS.md

Spring Boot 4 app (Java 17, 21 and 25) whose business logic is Python, run in-process by GraalPy. Java boots the Python
app, warms it up and forwards `/api/**` to it; everything else is Python. Data lives in MongoDB.

## Commands

```bash
./gradlew build                 # compile + tests (Testcontainers MongoDB: Docker must be running)
./gradlew :application:test             # integration tests only
./gradlew :application:bootRun          # needs MongoDB on localhost:27017 (docker run -d -p 27017:27017 mongo:8)
./gradlew :application:bootRun --args='--python.store=memory'   # no database
./gradlew :application:bootJar          # deployable fat jar: application/build/libs/application-0.1.0.jar
./gradlew -q :crypto:generateKeys       # optional keys for crypto's encrypt/sign: CRYPTO_FERNET_KEYS, CRYPTO_SIGNING_PRIVATE_KEY
./gradlew -q :security:devToken --args="1 'todos:read todos:write' admin"   # a JWT that bootRun accepts
```

**Java versions: two builds.** No GraalPy release runs on both 17 and 25, so `-PjavaVersion` picks one
(default 25):

| `-PjavaVersion` | GraalPy | Python | Bytecode | Jar |
|---|---|---|---|---|
| `21`, `25` | 25.6 | 3.12 | 21 | `application-0.1.0.jar` (runs on 21 and 25) |
| `17` | 23.1 | 3.10 | 17 | `application-0.1.0-java17.jar` (refuses to start on 22+) |

Both are pure JVM. On 23.1 the C-based `struct` is replaced at boot by `core/compat/struct.py`, so `struct`,
`base64` and `secrets` work (no float formats in `struct` on 17). Locally, point Gradle at other JDKs with
`-Porg.gradle.java.installations.paths=<jdk home>` if it doesn't find them.

CI (`../.github/workflows/spring-boot-graalpy.yml`) runs `./gradlew build -PjavaVersion=…` on Temurin 17, 21 and
25 for every push and PR touching this directory, then boots each fat jar with no configuration as a smoke test.
No key material is committed (`*.pem` is ignored): the build generates the test and dev JWT key pairs into
`build/` (`GenerateRsaKeyPair` in `buildSrc`), as are `bootRun`'s crypto keys (`:crypto:generateDevKeys`).
`../.github/workflows/secret-scan.yml` runs gitleaks over the whole history on every push and PR; a reviewed
false positive goes in `../.gitleaksignore` by fingerprint.

Always use `./gradlew` (Gradle 9.9.4). A system Gradle 8.x cannot run on JDK 25.
Python files are classpath resources: nothing checks them at compile time. A Python mistake shows up as a
boot failure or a test failure, so run `./gradlew :application:test` after every Python change.

## Layout

| Module | Gradle deps | Holds |
|---|---|---|
| `core` | GraalPy via `api` | `PythonRuntime.java` (context pool, warm-up, import hook), `DocumentStore.java` (persistence port); Python framework in `python/core/` |
| `security` | `api(project(":core"))`, Spring Security | Java: JWT filter chains (`PythonSecurityAutoConfiguration`); Python: `@public`, `@requires`, `Principal`, `JwtRoutePolicy` |
| `users`, `todos` | `api(project(":security"))` | flat Python package: `models.py`, `repository.py`, `service.py`, `controller.py`, `module.py` |
| `shopping` | `api(project(":security"))` | subdomain layout: `items/` (catalog) and `basket/`, each with `models/`, `repositories/`, `services/`, `controllers/` (+ `ports/`) and a `wiring.py` |
| `general` | `implementation` of `todos` + `shopping` | adapters joining the two through their ports |
| `crypto` | `api(project(":security"))`, Bouncy Castle | library: `cryptography`-shaped Python API (`crypto.fernet`, `crypto.aead`, `crypto.ed25519`, `crypto.kdf`, `crypto.passwords`) backed by `JavaCrypto.java` (JCA + Bouncy Castle); demo endpoints under `/crypto` |
| `application` | core; feature modules `runtimeOnly` | `Application`, catch-all `PythonController`, `MongoDocumentStore` |

Python lives in `<module>/src/main/resources/python/<module>/`, and each module also has
`src/main/resources/META-INF/graalpy-module` containing its name. `core/.../python/bootstrap.py` installs an
import hook that loads `.py` files from the Java classpath, then builds the app from every marker it finds.

Small modules stay flat. When a module grows, split it into subdomains as `shopping` does:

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

Use one file per class, named after it (`basket_service.py` -> `BasketService`). Every directory needs an
`__init__.py` (namespace packages are not supported by the import hook). Subdomains of the same module may use
each other's services directly; other modules are reached only through ports.

## Rules

- **Keep Java minimal.** No business logic, DTOs or routes in Java. New endpoints are Python controllers;
  `PythonController` forwards everything under `/api`.
- **Feature modules never import each other.** A module that needs something from outside declares a port
  (an ABC in its `ports.py`) with a no-op default. Only `general` imports more than one feature module, and it
  binds adapters to those ports. Respect this in Gradle too: feature modules depend only on `core`.
- **Layering:** controller -> service -> repository -> `DocumentStore`. Controllers parse requests and call one
  service method. Services hold the rules and raise domain errors (`core.errors`), never HTTP statuses.
  Repositories only map entities to documents and back.
- **Constructor injection via type hints.** Every `__init__` dependency needs a type hint; the container
  resolves by type. Bind each class in the module's `configure`. Use `Lazy[X]` to break a cycle.
- **Python is stateless.** A pool of contexts each runs its own copy of the app. Module-level or instance
  state is per context, so it is invisible to other requests. Everything shared goes through the repository.
- **Concurrency lives in the data.** Use unique indexes (`INDEXES`) for uniqueness. Give an entity a
  `version` field for optimistic locking, and mark read-modify-write service methods `@retry_on_conflict()`.
- **Warm-up must not touch the database.** `WARMUP` requests run on a throwaway in-memory app, so they must
  work against an empty `InMemoryStore`.
- **Every route is protected unless marked `@public`.** Java (Spring Security) validates the JWT; Python decides:
  add `@requires(scopes=("<module>:read",))` / `("<module>:write",)` (plus `roles=("admin",)` for admin-only),
  and enforce ownership with `Principal.of(request).require_owner(owner_id)` or `.owner_scope(...)`. Lookups by
  id take an `owner_id` filter and answer 404 for someone else's entity. Feature modules depend on `security`
  in Gradle and list it in `DEPENDS`.
- **Configuration and secrets come from `Settings`.** Inject `core.Settings` (Spring's `Environment`: properties,
  env vars) and read and validate it in a constructor, so a missing value fails the boot. Never generate keys
  in Python (each context would get its own) and never take keys from requests. Error messages name the
  setting, never its value. A feature whose setting is missing answers 503 (`NotConfiguredError`); the app
  still boots. Only a value that is set but invalid stops the boot. No insecure defaults (no generated or
  built-in keys).
- **No native Python packages.** The app is a plain fat jar on a stock JDK, so C-extension wheels
  (`cryptography`, `argon2-cffi`, `numpy`, ...) are out. Put a Java library behind a Python API instead: a Java
  class with `@HostAccess.Export` static methods (bytes as Base64 strings, expected failures as return values),
  listed in the module's `META-INF/graalpy-host-classes` so Python can `java.type(...)` it. `crypto` is the
  reference. Stdlib `hashlib`, `hmac`, `secrets` already work and need no bridge.

## Python pitfalls in this codebase

- **Python must run on 3.10 and 3.12** (the Java 17 build uses GraalPy 23.1). No `except*`, `typing.Self`,
  `tomllib`, `enum.StrEnum`, `datetime.UTC` or other 3.11+ features. Run the build with `-PjavaVersion=17` too.
- **Values from Java go through `core.host.from_host()`.** GraalPy 23.1 passes a Java `null` as an object that is
  `== None` but not `is None`. The existing boundaries (import hook, `boot`, `Application.handle`, `Settings`,
  `crypto._host`) already normalize; do the same for any new host object.

- Do not name controller methods `get`/`post`/`put`/`delete`: inside the class body that shadows the route
  decorators for every method after it. Use `find`, `create`, `remove` and so on.
- Do not name service methods `list` (or other builtins) when a later annotation uses `list[...]`.
- Filters are equality on top-level fields only (`find_all(owner_id=1, status="open")`).
  `InMemoryStore` must keep the same semantics as MongoDB for anything you add.
- Entities are `@dataclass`es with `id: int | None = None`. Decoding from documents follows the type hints,
  which support nested dataclasses, `list[X]`, `X | None`, `int`, `float`, `str` and `bool`.

## Key files

- `core/src/main/java/dev/graalpy/core/PythonRuntime.java`: pool, warm-up, `Classpath` host object
- `core/src/main/resources/python/bootstrap.py`: import hook + `boot(classpath, host_store)`
- `core/src/main/resources/python/core/`: `application.py` (module loading), `di.py`, `web.py`, `db.py`, `store.py`, `errors.py`
- `general/src/main/resources/python/general/adapters.py`: the reference for ports and adapters
- `application/src/test/java/dev/graalpy/application/ApplicationTest.java`: end-to-end tests, including concurrency

For step-by-step recipes (new module, endpoint, entity, port and adapter, index), see the skill in
`.claude/skills/spring-graalpy-architecture/SKILL.md`.
