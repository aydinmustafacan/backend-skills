package dev.graalpy.core;

import org.graalvm.polyglot.HostAccess;

/**
 * Read-only configuration for Python ({@code core.settings.Settings} wraps it). The application backs it with
 * Spring's Environment, so a value can come from application.properties, an environment variable
 * ({@code crypto.fernet.keys} -> {@code CRYPTO_FERNET_KEYS}), a secrets manager, and so on.
 *
 * <p>Every context in the pool reads the same values: this is how they share keys and other secrets, which
 * Python must never generate for itself.
 */
public interface Settings {
    /** No configuration at all. */
    Settings EMPTY = name -> null;

    /** The value, or {@code null} (Python {@code None}) if it is not set. */
    @HostAccess.Export
    String get(String name);
}
