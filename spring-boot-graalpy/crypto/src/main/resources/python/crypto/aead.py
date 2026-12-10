"""AESGCM and ChaCha20Poly1305 with the API of cryptography.hazmat.primitives.ciphers.aead.

encrypt() returns ciphertext || 16-byte tag; decrypt() raises InvalidTag if anything was tampered with.
A nonce must never be reused with the same key: use os.urandom(12) for each message."""
import secrets

from crypto._host import JavaCrypto, b64, check_bytes, unb64
from crypto.exceptions import InvalidTag


class _Aead:
    _key_sizes: tuple[int, ...] = ()
    _encrypt = _decrypt = None

    def __init__(self, key: bytes):
        key = check_bytes("key", key)
        if len(key) not in self._key_sizes:
            raise ValueError(f"{type(self).__name__} key must be {' or '.join(str(8 * n) for n in self._key_sizes)} bits")
        self._key = b64(key)

    def encrypt(self, nonce: bytes, data: bytes, associated_data: bytes | None) -> bytes:
        return unb64(type(self)._encrypt(self._key, self._nonce(nonce), b64(check_bytes("data", data)),
                                         b64(associated_data)))

    def decrypt(self, nonce: bytes, data: bytes, associated_data: bytes | None) -> bytes:
        plaintext = type(self)._decrypt(self._key, self._nonce(nonce), b64(check_bytes("data", data)),
                                        b64(associated_data))
        if plaintext is None:
            raise InvalidTag()
        return unb64(plaintext)

    @staticmethod
    def _nonce(nonce: bytes) -> str:
        nonce = check_bytes("nonce", nonce)
        if len(nonce) != 12:
            raise ValueError("nonce must be 12 bytes")
        return b64(nonce)


class AESGCM(_Aead):
    _key_sizes = (16, 24, 32)
    _encrypt = staticmethod(lambda *a: JavaCrypto.aesGcmEncrypt(*a))
    _decrypt = staticmethod(lambda *a: JavaCrypto.aesGcmDecrypt(*a))

    @staticmethod
    def generate_key(bit_length: int) -> bytes:
        if bit_length not in (128, 192, 256):
            raise ValueError("bit_length must be 128, 192 or 256")
        return secrets.token_bytes(bit_length // 8)


class ChaCha20Poly1305(_Aead):
    _key_sizes = (32,)
    _encrypt = staticmethod(lambda *a: JavaCrypto.chaCha20Poly1305Encrypt(*a))
    _decrypt = staticmethod(lambda *a: JavaCrypto.chaCha20Poly1305Decrypt(*a))

    @staticmethod
    def generate_key() -> bytes:
        return secrets.token_bytes(32)
