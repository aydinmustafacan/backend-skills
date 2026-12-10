package dev.graalpy.core;

import org.graalvm.polyglot.HostAccess;

/**
 * The persistence port Python repositories call (wrapped by {@code core.store.HostDocumentStore}).
 *
 * <p>Deliberately tiny and business-agnostic: documents and filters cross the boundary as JSON strings,
 * filters are plain equality matches, and outcomes Python must react to are returned as values instead of
 * thrown, so no Java exception type leaks into Python. Implementations must be thread-safe: every context in
 * the pool shares one instance (and so one connection pool).
 */
public interface DocumentStore {
    String OK = "ok";
    /** A unique index rejected the write. */
    String DUPLICATE = "duplicate";
    /** No document matched the filter (for versioned documents: someone else updated it first). */
    String MISSING = "missing";

    /** Matching documents as a JSON array, ordered by {@code _id}. */
    @HostAccess.Export
    String find(String collection, String filterJson);

    /** Next value of the collection's id sequence (atomic). */
    @HostAccess.Export
    long nextId(String collection);

    /** {@link #OK} or {@link #DUPLICATE}. */
    @HostAccess.Export
    String insert(String collection, String documentJson);

    /** Replaces the single document matching the filter: {@link #OK}, {@link #MISSING} or {@link #DUPLICATE}. */
    @HostAccess.Export
    String replace(String collection, String filterJson, String documentJson);

    /** Whether a document matching the filter was deleted. */
    @HostAccess.Export
    boolean delete(String collection, String filterJson);

    /** Idempotent. Options: {@code {"unique": bool, "partial": {field: value}}}. */
    @HostAccess.Export
    void ensureIndex(String collection, String keysJson, String optionsJson);
}
