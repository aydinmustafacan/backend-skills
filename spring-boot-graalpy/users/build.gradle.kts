// A self-contained feature module: knows only core.
dependencies {
    api(project(":security")) // brings core; Python authorization (@public, @requires, Principal)
}
