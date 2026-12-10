rootProject.name = "spring-boot-graalpy"

// Python feature modules: each ships a Python package (src/main/resources/python/<name>)
// plus a META-INF/graalpy-module marker, so the runtime discovers it from the classpath.
include("core", "users", "todos", "shopping", "general")

// A library module: a cryptography-like Python API backed by Java (JCA + Bouncy Castle) instead of
// native CPython extensions, so the app stays a plain fat jar on any JDK.
include("crypto")

// Spring Security for the Python app: JWT validation in Java (filter chains), authorization in Python
// (@public / @requires, ownership). Feature modules depend on it.
include("security")

// Spring Boot entry point: the only module that knows about HTTP on the Java side.
include("application")
