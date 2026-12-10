"""HKDF with the API of cryptography.hazmat.primitives.kdf.hkdf (SHA-256 only).

For PBKDF2 use the standard library: hashlib.pbkdf2_hmac already runs on the JVM under GraalPy."""
from crypto._host import JavaCrypto, b64, check_bytes, unb64
from crypto.exceptions import InvalidKey


class SHA256:
    """Stands in for cryptography.hazmat.primitives.hashes.SHA256()."""
    name = "sha256"
    digest_size = 32


class HKDF:
    def __init__(self, algorithm, length: int, salt: bytes | None, info: bytes | None):
        if getattr(algorithm, "name", None) != "sha256":
            raise ValueError("only SHA256 is supported")
        if not 0 < length <= 255 * 32:
            raise ValueError("length must be between 1 and 8160")
        self._length, self._salt, self._info = length, salt, info or b""
        self._used = False

    def derive(self, key_material: bytes) -> bytes:
        if self._used:
            raise RuntimeError("HKDF instances can only be used once")  # same rule as cryptography
        self._used = True
        return unb64(JavaCrypto.hkdfSha256(b64(check_bytes("key_material", key_material)), b64(self._salt),
                                           b64(self._info), self._length))

    def verify(self, key_material: bytes, expected_key: bytes) -> None:
        if not JavaCrypto.constantTimeEquals(b64(self.derive(key_material)), b64(expected_key)):
            raise InvalidKey()
