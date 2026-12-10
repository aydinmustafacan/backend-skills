"""Fernet (https://github.com/fernet/spec) with the API of cryptography.fernet; tokens are interchangeable.

The AES-128-CBC step runs in Java; the HMAC-SHA256 and Base64 use GraalPy's standard library."""
import base64
import binascii
import hmac
import os
import struct
import time

from crypto._host import JavaCrypto, b64, check_bytes, unb64

_VERSION = 0x80
_MAX_CLOCK_SKEW = 60


class InvalidToken(Exception):
    pass


class Fernet:
    def __init__(self, key: bytes | str):
        try:
            raw = base64.urlsafe_b64decode(key)
        except (binascii.Error, ValueError) as e:
            raise ValueError("Fernet key must be 32 url-safe base64-encoded bytes.") from e
        if len(raw) != 32:
            raise ValueError("Fernet key must be 32 url-safe base64-encoded bytes.")
        self._signing_key, self._encryption_key = raw[:16], b64(raw[16:])

    @staticmethod
    def generate_key() -> bytes:
        return base64.urlsafe_b64encode(os.urandom(32))

    def encrypt(self, data: bytes) -> bytes:
        return self.encrypt_at_time(data, int(time.time()))

    def encrypt_at_time(self, data: bytes, current_time: int) -> bytes:
        iv = os.urandom(16)
        ciphertext = unb64(JavaCrypto.aesCbcEncrypt(self._encryption_key, b64(iv), b64(check_bytes("data", data))))
        body = struct.pack(">BQ", _VERSION, current_time) + iv + ciphertext
        return base64.urlsafe_b64encode(body + hmac.digest(self._signing_key, body, "sha256"))

    def decrypt(self, token: bytes | str, ttl: int | None = None) -> bytes:
        return self.decrypt_at_time(token, ttl, int(time.time())) if ttl is not None else self._decrypt(token, None, None)

    def decrypt_at_time(self, token: bytes | str, ttl: int, current_time: int) -> bytes:
        return self._decrypt(token, ttl, current_time)

    def extract_timestamp(self, token: bytes | str) -> int:
        data = self._verified(token)
        return struct.unpack(">Q", data[1:9])[0]

    def _decrypt(self, token, ttl, current_time) -> bytes:
        data = self._verified(token)
        timestamp = struct.unpack(">Q", data[1:9])[0]
        if ttl is not None and (timestamp + ttl < current_time or current_time + _MAX_CLOCK_SKEW < timestamp):
            raise InvalidToken
        plaintext = JavaCrypto.aesCbcDecrypt(self._encryption_key, b64(data[9:25]), b64(data[25:-32]))
        if plaintext is None:
            raise InvalidToken
        return unb64(plaintext)

    def _verified(self, token) -> bytes:
        if isinstance(token, str):
            token = token.encode("ascii", "replace")
        try:
            data = base64.urlsafe_b64decode(token)
        except (TypeError, binascii.Error, ValueError):
            raise InvalidToken from None
        if len(data) < 57 or data[0] != _VERSION or (len(data) - 57) % 16:
            raise InvalidToken
        if not hmac.compare_digest(hmac.digest(self._signing_key, data[:-32], "sha256"), data[-32:]):
            raise InvalidToken
        return data


class MultiFernet:
    """Key rotation, as cryptography.fernet.MultiFernet: encrypts with the first key, decrypts with any.

    To rotate: put a new key first, keep the old ones after it, optionally rotate() stored tokens, then drop
    the old keys once nothing needs them."""

    def __init__(self, fernets):
        fernets = list(fernets)
        if not fernets:
            raise ValueError("MultiFernet requires at least one Fernet instance")
        self._fernets = fernets

    def encrypt(self, msg: bytes) -> bytes:
        return self._fernets[0].encrypt(msg)

    def encrypt_at_time(self, msg: bytes, current_time: int) -> bytes:
        return self._fernets[0].encrypt_at_time(msg, current_time)

    def decrypt(self, msg: bytes | str, ttl: int | None = None) -> bytes:
        for f in self._fernets:
            try:
                return f.decrypt(msg, ttl)
            except InvalidToken:
                pass
        raise InvalidToken

    def decrypt_at_time(self, msg: bytes | str, ttl: int, current_time: int) -> bytes:
        for f in self._fernets:
            try:
                return f.decrypt_at_time(msg, ttl, current_time)
            except InvalidToken:
                pass
        raise InvalidToken

    def rotate(self, msg: bytes | str) -> bytes:
        """Re-encrypt a token under the newest key, keeping its original timestamp."""
        for f in self._fernets:
            try:
                timestamp = f.extract_timestamp(msg)
                plaintext = f.decrypt(msg)
                break
            except InvalidToken:
                pass
        else:
            raise InvalidToken
        return self._fernets[0].encrypt_at_time(plaintext, timestamp)
