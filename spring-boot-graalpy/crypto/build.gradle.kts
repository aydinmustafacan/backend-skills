// A library module: Python gets a `cryptography`-like API (python/crypto/) whose primitives run in Java
// (JavaCrypto: the JDK's JCA, plus Bouncy Castle for Argon2). Everything is JVM bytecode, so the fat jar
// needs no native code and no GraalVM JDK. Other modules may depend on it like they depend on core.
dependencies {
    api(project(":security")) // brings core; Python authorization (@public, @requires, Principal)
    implementation(libs.bouncycastle)
}

// ./gradlew -q :crypto:generateKeys  -> fresh keys as environment variables, for your secret store
tasks.register<JavaExec>("generateKeys") {
    group = "crypto"
    description = "Prints new Fernet and Ed25519 keys as environment variables"
    classpath = sourceSets["main"].runtimeClasspath
    mainClass = "dev.graalpy.crypto.KeyGenerator"
}
