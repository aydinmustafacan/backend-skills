"""Stand-ins for standard-library modules that a GraalPy runtime cannot load in pure-JVM mode. Installed by
bootstrap.py only when the real module fails to import (today: `struct` on GraalPy 23.1, the Java 17 build)."""
