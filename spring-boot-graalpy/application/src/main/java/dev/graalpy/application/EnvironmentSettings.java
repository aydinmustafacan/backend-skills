package dev.graalpy.application;

import dev.graalpy.core.Settings;
import org.springframework.core.env.Environment;

/** Python's settings, read from Spring's Environment: properties files, environment variables, secret stores. */
class EnvironmentSettings implements Settings {
    private final Environment environment;

    EnvironmentSettings(Environment environment) { this.environment = environment; }

    @Override
    public String get(String name) { return environment.getProperty(name); }

    @Override
    public String toString() { return "Spring Environment"; } // never print values: some are secrets
}
