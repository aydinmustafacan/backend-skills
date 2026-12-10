"""Argon2id password hashing with the API of argon2-cffi's PasswordHasher and its PHC string format
($argon2id$v=19$m=...,t=...,p=...$salt$hash), so hashes move freely between this app and CPython services."""
import base64
import os
import re

from crypto._host import JavaCrypto, b64, unb64

_PHC = re.compile(r"^\$argon2id\$v=19\$m=(\d+),t=(\d+),p=(\d+)\$([A-Za-z0-9+/]+)\$([A-Za-z0-9+/]+)$")


class VerifyMismatchError(Exception):
    pass


class InvalidHashError(ValueError):
    pass


def _b64_nopad(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii").rstrip("=")


def _unb64_nopad(text: str) -> bytes:
    return base64.b64decode(text + "=" * (-len(text) % 4))


class PasswordHasher:
    # OWASP's minimum for Argon2id: 19 MiB, 2 passes, 1 lane (argon2-cffi defaults to 64 MiB, 3, 4).
    def __init__(self, time_cost: int = 2, memory_cost: int = 19456, parallelism: int = 1,
                 hash_len: int = 32, salt_len: int = 16):
        self.time_cost, self.memory_cost, self.parallelism = time_cost, memory_cost, parallelism
        self.hash_len, self.salt_len = hash_len, salt_len

    def hash(self, password: str | bytes) -> str:
        salt = os.urandom(self.salt_len)
        digest = self._derive(password, salt, self.time_cost, self.memory_cost, self.parallelism, self.hash_len)
        return (f"$argon2id$v=19$m={self.memory_cost},t={self.time_cost},p={self.parallelism}"
                f"${_b64_nopad(salt)}${_b64_nopad(digest)}")

    def verify(self, hash: str, password: str | bytes) -> bool:
        match = _PHC.match(hash)
        if not match:
            raise InvalidHashError("not an argon2id v19 PHC string")
        m, t, p = (int(g) for g in match.groups()[:3])
        salt, expected = _unb64_nopad(match.group(4)), _unb64_nopad(match.group(5))
        actual = self._derive(password, salt, t, m, p, len(expected))
        if not JavaCrypto.constantTimeEquals(b64(actual), b64(expected)):
            raise VerifyMismatchError("The password does not match the supplied hash")
        return True

    def check_needs_rehash(self, hash: str) -> bool:
        match = _PHC.match(hash)
        return not match or (int(match.group(1)), int(match.group(2)), int(match.group(3))) != (
            self.memory_cost, self.time_cost, self.parallelism)

    @staticmethod
    def _derive(password, salt: bytes, t: int, m: int, p: int, length: int) -> bytes:
        secret = password.encode("utf-8") if isinstance(password, str) else bytes(password)
        return unb64(JavaCrypto.argon2id(b64(secret), b64(salt), t, m, p, length))
