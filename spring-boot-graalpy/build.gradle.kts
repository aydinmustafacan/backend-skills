plugins {
    alias(libs.plugins.spring.boot) apply false
}

subprojects {
    group = "dev.graalpy"
    version = "0.1.0"

    apply(plugin = "java-library")

    repositories { mavenCentral() }

    // Supported runtimes: Java 17, 21 and 25, in two builds (no GraalPy release runs on both 17 and 25; see
    // core/build.gradle.kts). -PjavaVersion=17|21|25 (default 25) picks the JDK that compiles and runs the tests:
    //   17     -> bytecode for 17, GraalPy 23.1; the jar is named *-java17.jar
    //   21, 25 -> bytecode for 21 (GraalPy 25.6's minimum), so one jar runs on both
    val javaVersion = providers.gradleProperty("javaVersion").getOrElse("25")
    require(javaVersion in setOf("17", "21", "25")) { "javaVersion must be 17, 21 or 25, got $javaVersion" }
    extensions.configure<JavaPluginExtension> {
        toolchain { languageVersion = JavaLanguageVersion.of(javaVersion) }
    }

    tasks.withType<JavaCompile>().configureEach { options.release = if (javaVersion == "17") 17 else 21 }
}
