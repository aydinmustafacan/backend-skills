import org.springframework.boot.gradle.plugin.SpringBootPlugin

plugins {
    alias(libs.plugins.spring.boot)
}

dependencies {
    implementation(platform(SpringBootPlugin.BOM_COORDINATES))
    testImplementation(platform(SpringBootPlugin.BOM_COORDINATES))

    implementation(project(":core"))
    // Feature modules are only needed at runtime: Java never references their code,
    // the Python runtime discovers them on the classpath.
    runtimeOnly(project(":users"))
    runtimeOnly(project(":todos"))
    runtimeOnly(project(":shopping"))
    runtimeOnly(project(":general"))
    runtimeOnly(project(":crypto"))
    // Spring Security auto-configuration (JWT filter chains) + the Python `security` package
    runtimeOnly(project(":security"))

    implementation(libs.spring.boot.starter.webmvc)
    implementation(libs.spring.boot.starter.mongodb)

    testImplementation(libs.spring.boot.starter.webmvc.test)
    testImplementation(libs.spring.boot.testcontainers)
    testImplementation(libs.testcontainers.mongodb)
    testImplementation(libs.testcontainers.junit)
    // mints test tokens with Nimbus, the same version Spring Security validates them with
    testImplementation(libs.spring.boot.starter.security.oauth2.resource.server)
    testRuntimeOnly(libs.junit.launcher)
}

tasks.test { useJUnitPlatform() }

// The Java 17 build contains a different GraalPy, so its jar gets its own name: application-0.1.0-java17.jar.
if (providers.gradleProperty("javaVersion").getOrElse("25") == "17") {
    tasks.named<org.springframework.boot.gradle.tasks.bundling.BootJar>("bootJar") { archiveClassifier = "java17" }
}

// Tests: a JWT issuer key pair generated into build/ (never committed). Tokens.java signs with jwt/private.pem from
// the test classpath; the app under test trusts jwt/public.pem (src/test/resources/config/application.properties).
val testJwtKeys = tasks.register<GenerateRsaKeyPair>("generateTestJwtKeys") {
    outputDirectory = layout.buildDirectory.dir("generated/test-jwt/jwt")
}
sourceSets["test"].resources.srcDir(layout.buildDirectory.dir("generated/test-jwt"))
tasks.named("processTestResources") { dependsOn(testJwtKeys) }

// Local development only: throwaway crypto keys and a dev JWT issuer key pair, both generated into build/
// (crypto/build/dev-crypto/, security/build/dev-jwt/), never committed and never in the jar. Mint tokens with
// ./gradlew -q :security:devToken --args="<user id> <scopes> [roles]". Real deployments configure their own keys
// (./gradlew -q :crypto:generateKeys); without them crypto's keyed endpoints answer 503.
tasks.named<org.springframework.boot.gradle.tasks.run.BootRun>("bootRun") {
    dependsOn(":security:generateDevJwtKeys", ":crypto:generateDevKeys")
    systemProperty("spring.config.import",
        "file:" + project(":crypto").layout.buildDirectory.file("dev-crypto/crypto-dev.properties").get().asFile.absolutePath)
    val jwt = "SPRING_SECURITY_OAUTH2_RESOURCESERVER_JWT_"
    environment(jwt + "PUBLICKEYLOCATION",
        "file:" + project(":security").layout.buildDirectory.file("dev-jwt/public.pem").get().asFile.absolutePath)
    environment("SECURITY_JWT_ISSUER", "https://dev.issuer.invalid")
    environment(jwt + "AUDIENCES", "graalpy-api")
}
