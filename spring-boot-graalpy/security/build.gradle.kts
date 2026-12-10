// Spring Security for the Python app. Java authenticates (validates the JWT in every filter chain); Python
// authorizes (python/security/: @public, @requires, ownership). Feature modules depend on it like on core.
dependencies {
    val bom = platform("org.springframework.boot:spring-boot-dependencies:${libs.versions.spring.boot.get()}")
    implementation(bom)
    api(project(":core"))
    implementation(libs.spring.boot.starter.security.oauth2.resource.server)
    compileOnly(bom)
    compileOnly(libs.jakarta.servlet.api) // provided by the web server at runtime
}

// Local development: a dev JWT issuer whose key pair is generated into build/dev-jwt/ (never committed, never in
// the jar). bootRun trusts it; devToken mints tokens with it:
// ./gradlew -q :security:devToken --args="1 'todos:read todos:write shopping:read shopping:write' admin"
val devJwtKeys = tasks.register<GenerateRsaKeyPair>("generateDevJwtKeys") {
    group = "security"
    description = "Generates the dev JWT issuer's RSA key pair into build/dev-jwt/ (kept until clean)"
    outputDirectory = layout.buildDirectory.dir("dev-jwt")
}
val dev: SourceSet = sourceSets.create("dev") {
    compileClasspath += sourceSets["main"].runtimeClasspath
    runtimeClasspath += sourceSets["main"].runtimeClasspath
}
tasks.register<JavaExec>("devToken") {
    group = "security"
    description = "Prints a JWT for bootRun: devToken --args=\"<user id> '<scopes>' [roles]\""
    classpath = dev.runtimeClasspath
    mainClass = "dev.graalpy.security.dev.DevToken"
    dependsOn(devJwtKeys)
    // a system property, since --args would replace args
    systemProperty("dev.key", layout.buildDirectory.file("dev-jwt/private.pem").get().asFile.absolutePath)
}
