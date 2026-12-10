// The composition module: it is the only place that knows both todos and shopping,
// and wires them together through adapters that implement each module's ports.
dependencies {
    implementation(project(":todos"))
    implementation(project(":shopping"))
}
