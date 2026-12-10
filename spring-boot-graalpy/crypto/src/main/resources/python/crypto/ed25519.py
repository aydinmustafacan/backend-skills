"""Ed25519 signatures with the API of cryptography.hazmat.primitives.asymmetric.ed25519 (raw 32-byte keys)."""
from crypto._host import JavaCrypto, b64, check_bytes, unb64
from crypto.exceptions import InvalidSignature


class Ed25519PublicKey:
    def __init__(self, raw: bytes):
        self._raw = raw

    @classmethod
    def from_public_bytes(cls, data: bytes) -> "Ed25519PublicKey":
        data = check_bytes("data", data)
        if len(data) != 32:
            raise ValueError("An Ed25519 public key is 32 bytes long")
        return cls(data)

    def public_bytes_raw(self) -> bytes:
        return self._raw

    def verify(self, signature: bytes, data: bytes) -> None:
        signature = check_bytes("signature", signature)
        if len(signature) != 64 or not JavaCrypto.ed25519Verify(b64(self._raw), b64(signature),
                                                               b64(check_bytes("data", data))):
            raise InvalidSignature()


class Ed25519PrivateKey:
    def __init__(self, raw: bytes):
        self._raw = raw

    @classmethod
    def generate(cls) -> "Ed25519PrivateKey":
        return cls(unb64(JavaCrypto.randomBytes(32)))

    @classmethod
    def from_private_bytes(cls, data: bytes) -> "Ed25519PrivateKey":
        data = check_bytes("data", data)
        if len(data) != 32:
            raise ValueError("An Ed25519 private key is 32 bytes long")
        return cls(data)

    def private_bytes_raw(self) -> bytes:
        return self._raw

    def public_key(self) -> Ed25519PublicKey:
        return Ed25519PublicKey(unb64(JavaCrypto.ed25519PublicKey(b64(self._raw))))

    def sign(self, data: bytes) -> bytes:
        return unb64(JavaCrypto.ed25519Sign(b64(self._raw), b64(check_bytes("data", data))))
