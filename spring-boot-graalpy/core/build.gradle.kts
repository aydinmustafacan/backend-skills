// GraalPy and the polyglot embedding API. Which GraalPy depends on the target Java (-PjavaVersion, default 25):
//   21, 25 -> GraalPy 25.6 (Python 3.12), pure JVM.
//   17     -> GraalPy 23.1 (Python 3.10), also pure JVM. Its `struct` is a C module (it would need GraalVM's LLVM
//             runtime, which loads native libraries and proved unreliable here), so bootstrap.py swaps in a pure-Python
//             one (python/core/compat/struct.py); base64 and secrets, which import struct, then work as usual.
// The two builds produce different jars: a Java 17 jar does not run on 22+, a 21/25 jar does not run on 17.
val java17 = providers.gradleProperty("javaVersion").getOrElse("25") == "17"

dependencies {
    if (java17) {
        api(libs.graalvm.polyglot.java17)
        api(libs.graalpy.language.java17) { artifact { type = "pom" } }
    } else {
        api(libs.graalvm.polyglot) // Context, Engine, HostAccess: the embedding API
        api(libs.graalpy.language) {
            // python-community is a POM-only aggregate of the language + its resources
            artifact { type = "pom" }
        }
    }
}

// The GraalPy line this jar was built with, so PythonRuntime can refuse a JVM it cannot run on, with a clear message.
tasks.processResources {
    val line = if (java17) "23.1" else "25.6"
    inputs.property("graalpyLine", line)
    filesMatching("graalpy-build.properties") { expand("graalpyLine" to line) }
}
