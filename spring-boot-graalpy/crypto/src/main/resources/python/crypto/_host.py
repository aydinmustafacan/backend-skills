"""The Java side: dev.graalpy.crypto.JavaCrypto, reachable because META-INF/graalpy-host-classes lists it.

Bytes cross the boundary as Base64 text; these helpers keep that detail out of the public API."""
import base64

import java

from core.host import from_host


class _FromHost:
    """Calls the Java class and normalizes what comes back (a Java null is None on every GraalPy version)."""

    def __init__(self, target):
        self._target = target

    def __getattr__(self, name):
        method = getattr(self._target, name)
        return lambda *args: from_host(method(*args))


JavaCrypto = _FromHost(java.type("dev.graalpy.crypto.JavaCrypto"))


def b64(data: bytes | None) -> str | None:
    return None if data is None else base64.b64encode(data).decode("ascii")


def unb64(text) -> bytes | None:
    return None if text is None else base64.b64decode(str(text))


def check_bytes(name: str, value) -> bytes:
    if not isinstance(value, (bytes, bytearray, memoryview)):
        raise TypeError(f"{name} must be bytes-like")
    return bytes(value)
