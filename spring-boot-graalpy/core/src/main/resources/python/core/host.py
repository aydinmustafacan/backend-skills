"""Values that come from Java.

GraalPy 23.1 (the line that runs on Java 17) hands a Java null to Python as a foreign object that equals None but
is not None, so `x is None` misses it; GraalPy 24+ passes None. Normalize everything Java returns or passes in
with from_host(), at the boundary, so the rest of the Python code can keep using `is None`.
"""


def from_host(value):
    return None if value is None or value == None else value  # noqa: E711 (a foreign null only answers ==)
