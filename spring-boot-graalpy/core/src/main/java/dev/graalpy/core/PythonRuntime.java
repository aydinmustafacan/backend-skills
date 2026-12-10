package dev.graalpy.core;

import org.graalvm.polyglot.Context;
import org.graalvm.polyglot.Engine;
import org.graalvm.polyglot.HostAccess;
import org.graalvm.polyglot.Source;
import org.graalvm.polyglot.Value;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

/**
 * Hosts the Python application. All business logic lives in Python; this class only boots it,
 * warms it up and forwards requests to it.
 *
 * <p><b>A pool of contexts.</b> A context runs Python on one thread at a time, so the runtime keeps
 * {@code poolSize} contexts sharing one Engine (parsed code is shared). Each holds its own instance of the
 * Python app, so the app must keep no state in Python: data lives behind the shared {@link DocumentStore}.
 * Without a store the app falls back to a Python dict, which lives in a single context, so the pool
 * shrinks to one.
 *
 * <p><b>Modules from the classpath.</b> Every Gradle feature module ships its Python package under
 * {@code python/<name>/} plus a {@code META-INF/graalpy-module} marker. {@code python/bootstrap.py} (in core)
 * installs an import hook that reads {@code .py} files through {@link Classpath}, so a module is "installed"
 * simply by being a dependency of the app.
 *
 * <p><b>Java libraries for Python, by allowlist.</b> Python may only look up the Java classes that some module
 * lists in a {@code META-INF/graalpy-host-classes} file (one fully qualified name per line), and of those it
 * only sees members annotated {@link HostAccess.Export}. This is how a module puts a JVM library (JCA, Bouncy
 * Castle, ...) behind a Python API instead of a native CPython extension: see the {@code crypto} module.
 *
 * <p><b>Warm-up at construction, never against the real database.</b> Each context first builds a throwaway
 * app on an in-memory store and replays every module's sample requests through the same Java-to-Python path
 * a real request uses; then it builds the real app on the given store. Same Python code, so it is warm, and
 * no sample data ever reaches the database. Built as a Spring bean, this all happens before the web server
 * accepts connections.
 */
public final class PythonRuntime implements AutoCloseable {
    private static final HostAccess HOST_ACCESS = HostAccess.newBuilder(HostAccess.EXPLICIT)
            .allowArrayAccess(true)
            .allowAccessInheritance(true) // @Export on DocumentStore's methods covers its implementations
            .build();

    /**
     * Request attribute holding the caller's verified JWT claims as JSON, set by the security module after it has
     * checked the token. Absent means anonymous.
     */
    public static final String PRINCIPAL_ATTRIBUTE = "dev.graalpy.principal";

    private final Engine engine;
    private final List<Slot> all = new ArrayList<>();
    private final BlockingQueue<Slot> pool;
    private final Duration borrowTimeout;
    private final List<Route> publicRoutes;

    public record Response(int status, String body) {}

    /** A route Python serves without an identity: HTTP method and path template ({@code /items/{id}}). */
    public record Route(String method, String path) {}

    /** Thrown when no context frees up within the borrow timeout. */
    public static final class BusyException extends RuntimeException {
        BusyException(String message) { super(message); }
    }

    private record Slot(Context context, Value app) {}

    /**
     * @param store    where the data lives, or {@code null} for an in-memory Python dict (forces one context)
     * @param settings configuration Python reads at boot (keys, tuning); the warm-up app sees it too
     */
    public PythonRuntime(int poolSize, Duration borrowTimeout, int warmupRounds, DocumentStore store,
                         Settings settings) {
        this.borrowTimeout = borrowTimeout;
        requireSupportedJvm();
        int size = store == null ? 1 : poolSize;
        var builder = Engine.newBuilder("python").option("engine.WarnInterpreterOnly", "false");
        try (Engine probe = Engine.newBuilder().option("engine.WarnInterpreterOnly", "false").build()) {
            // Only GraalVM JDKs have this option; keep the JIT off there too unless -Dpython.jit=true.
            if (probe.getOptions().get("engine.Compilation") != null) {
                builder.option("engine.Compilation", String.valueOf(Boolean.getBoolean("python.jit")));
            }
        }
        engine = builder.build();

        var classpath = new Classpath(getClass().getClassLoader());
        Set<String> hostClasses = classpath.hostClasses();
        Source bootstrap = Source.newBuilder("python", classpath.read("python/bootstrap.py"), "bootstrap.py")
                .buildLiteral();
        long t0 = System.nanoTime();
        // Contexts are independent, so they boot and warm up in parallel (one thread each).
        // (No try-with-resources: ExecutorService is only AutoCloseable from Java 19, and we support 17.)
        var executor = Executors.newFixedThreadPool(size);
        try {
            List<Future<Slot>> slots = new ArrayList<>();
            for (int i = 0; i < size; i++) {
                slots.add(executor.submit(() -> {
                    Context context = Context.newBuilder("python").engine(engine).allowHostAccess(HOST_ACCESS)
                            .allowHostClassLookup(hostClasses::contains) // java.type(...) only for listed classes
                            .hostClassLoader(classpath.loader)
                            .build();
                    context.eval(bootstrap);
                    Value boot = context.getBindings("python").getMember("boot");
                    warmUp(boot.execute(classpath, null, settings, true), warmupRounds);
                    return new Slot(context, boot.execute(classpath, store, settings, false));
                }));
            }
            for (Future<Slot> slot : slots) all.add(slot.get());
        } catch (InterruptedException | ExecutionException e) {
            all.forEach(slot -> slot.context().close());
            engine.close();
            throw new IllegalStateException("Python app failed to boot", e instanceof ExecutionException ? e.getCause() : e);
        } finally {
            executor.shutdownNow();
        }
        pool = new ArrayBlockingQueue<>(size, false, all);
        Value routes = all.get(0).app().invokeMember("public_routes");
        List<Route> found = new ArrayList<>();
        for (long i = 0; i < routes.getArraySize(); i++) {
            Value r = routes.getArrayElement(i);
            found.add(new Route(r.getArrayElement(0).asString(), r.getArrayElement(1).asString()));
        }
        publicRoutes = List.copyOf(found);
        System.out.printf("Python app %s: %d context(s) on %s, booted and warmed up (%d rounds) in %d ms, runtime: %s%n",
                List.of(classpath.modules()), size, store == null ? "an in-memory dict" : store,
                warmupRounds, (System.nanoTime() - t0) / 1_000_000, engine.getImplementationName());
    }

    /**
     * The Java 17 build bundles GraalPy 23.1, which crashes on Java 22+ (it uses an Unsafe method JDK 22 removed).
     * Say so up front instead of failing deep inside Truffle. (A Java 21/25 jar on Java 17 already fails with
     * UnsupportedClassVersionError, since it is compiled for 21.)
     */
    private static void requireSupportedJvm() {
        var build = new java.util.Properties();
        try (InputStream in = PythonRuntime.class.getResourceAsStream("/graalpy-build.properties")) {
            if (in != null) build.load(in);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        int java = Runtime.version().feature();
        if ("23.1".equals(build.getProperty("graalpy.line")) && java >= 22) {
            throw new IllegalStateException("This is the Java 17 build (GraalPy 23.1), which cannot run on Java " + java
                    + ". Use the Java 21/25 build (./gradlew build -PjavaVersion=21 or 25) on this JVM.");
        }
    }

    /** Routes the Python modules declare public (everything else needs an identity). */
    public List<Route> publicRoutes() { return publicRoutes; }

    /** An anonymous request. */
    public Response handle(String method, String path, String query, String body) {
        return handle(method, path, query, body, null);
    }

    /**
     * Forwards one HTTP request to the Python router. Python answers {@code (status, json)}.
     *
     * @param principal the caller's verified JWT claims as JSON, or {@code null} if anonymous
     */
    public Response handle(String method, String path, String query, String body, String principal) {
        Slot slot;
        try {
            slot = pool.poll(borrowTimeout.toMillis(), TimeUnit.MILLISECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new BusyException("interrupted while waiting for a Python context");
        }
        if (slot == null) throw new BusyException("all Python contexts busy");
        try {
            return call(slot.app(), method, path, query, body, principal);
        } finally {
            pool.add(slot);
        }
    }

    private static Response call(Value app, String method, String path, String query, String body, String principal) {
        Value result = app.invokeMember("handle", method, path, query, body, principal);
        return new Response(result.getArrayElement(0).asInt(), result.getArrayElement(1).asString());
    }

    /**
     * Replays each module's sample requests ({@code WARMUP} in its module.py) on a throwaway in-memory app.
     * The first calls import modules lazily, fill inline caches and specialise interpreter nodes, and HotSpot
     * compiles GraalPy's own (Java) interpreter once it is hot.
     */
    private static void warmUp(Value app, int rounds) {
        Value samples = app.invokeMember("warmup_requests");
        for (int i = 0; i < rounds; i++) {
            for (long j = 0; j < samples.getArraySize(); j++) {
                Value s = samples.getArrayElement(j);
                call(app, s.getArrayElement(0).asString(), s.getArrayElement(1).asString(), null,
                        s.getArrayElement(2).isNull() ? null : s.getArrayElement(2).asString(), null);
            }
        }
    }

    @Override
    public void close() {
        all.forEach(slot -> slot.context().close());
        engine.close();
    }

    /** Read-only access to classpath resources, for the Python import hook. */
    public static final class Classpath {
        private final ClassLoader loader;

        Classpath(ClassLoader loader) { this.loader = loader; }

        /** Source of a classpath resource, or {@code null} (Python {@code None}) if it does not exist. */
        @HostAccess.Export
        public String read(String path) {
            try (InputStream in = loader.getResourceAsStream(path)) {
                return in == null ? null : new String(in.readAllBytes(), StandardCharsets.UTF_8);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        }

        /** Names of all Python modules on the classpath (one per {@code META-INF/graalpy-module} marker). */
        @HostAccess.Export
        public String[] modules() {
            return lines("META-INF/graalpy-module").toArray(String[]::new);
        }

        /** Java classes Python may look up with {@code java.type}: every {@code META-INF/graalpy-host-classes}. */
        Set<String> hostClasses() {
            return new LinkedHashSet<>(lines("META-INF/graalpy-host-classes"));
        }

        /** Non-blank, non-comment lines of every classpath resource with this name. */
        private List<String> lines(String resource) {
            try {
                List<String> lines = new ArrayList<>();
                for (URL url : Collections.list(loader.getResources(resource))) {
                    try (InputStream in = url.openStream()) {
                        new String(in.readAllBytes(), StandardCharsets.UTF_8).lines().map(String::strip)
                                .filter(line -> !line.isEmpty() && !line.startsWith("#")).forEach(lines::add);
                    }
                }
                return lines;
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        }
    }
}
