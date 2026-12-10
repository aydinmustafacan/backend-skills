import base64
import binascii

from core import ValidationError
from crypto.config import CryptoConfig
from crypto.demo import known_answers
from crypto.exceptions import InvalidSignature
from crypto.fernet import InvalidToken
from crypto.passwords import InvalidHashError, VerifyMismatchError

MAX_PLAINTEXT = 64 * 1024
MAX_TOKEN = 2 * MAX_PLAINTEXT   # base64 plus Fernet overhead, generously
MAX_PASSWORD = 1024             # Argon2 cost does not depend on length, but bound request work anyway
MIN_PASSWORD = 8


class CryptoService:
    """Uses the crypto package as it would use `cryptography`. Every key comes from CryptoConfig (validated at
    boot, identical in every context); no key is ever accepted from, or returned in, a request."""

    def __init__(self, config: CryptoConfig):
        self._config = config

    def self_test(self) -> dict[str, bool]:
        return known_answers.run()

    def hash_password(self, password: str) -> str:
        if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
            raise ValidationError(f"password must be {MIN_PASSWORD} to {MAX_PASSWORD} characters")
        return self._config.password_hasher.hash(password)

    def verify_password(self, password: str, password_hash: str) -> dict[str, bool]:
        """`needs_rehash`: the hash uses old cost settings; re-hash the password now that you know it."""
        if len(password) > MAX_PASSWORD or len(password_hash) > 512:
            return {"valid": False, "needs_rehash": False}
        hasher = self._config.password_hasher
        try:
            hasher.verify(password_hash, password)
        except VerifyMismatchError:
            return {"valid": False, "needs_rehash": False}
        except InvalidHashError as e:
            raise ValidationError(str(e)) from None
        return {"valid": True, "needs_rehash": hasher.check_needs_rehash(password_hash)}

    def encrypt(self, plaintext: str) -> str:
        data = plaintext.encode()
        if len(data) > MAX_PLAINTEXT:
            raise ValidationError(f"plaintext must be at most {MAX_PLAINTEXT} bytes")
        return self._config.fernet.encrypt(data).decode()

    def decrypt(self, token: str) -> str:
        """Also accepts tokens made with any older key still configured (rotation)."""
        if len(token) > MAX_TOKEN:
            raise ValidationError("invalid token")
        try:
            return self._config.fernet.decrypt(token, self._config.fernet_ttl).decode()
        except (InvalidToken, UnicodeDecodeError):
            raise ValidationError("invalid token") from None  # one message: do not say why it failed

    def rotate(self, token: str) -> str:
        """Re-encrypts a stored token under the newest key, so an old key can eventually be removed."""
        if len(token) > MAX_TOKEN:
            raise ValidationError("invalid token")
        try:
            return self._config.fernet.rotate(token).decode()
        except InvalidToken:
            raise ValidationError("invalid token") from None

    def signing_keys(self) -> list[dict]:
        """Public keys only, like a JWKS document: what others need to verify our signatures."""
        return [{"key_id": kid, "public_key": _b64(key.public_bytes_raw()), "current": kid == self._config.signing_key_id}
                for kid, key in self._config.verification_keys.items()]

    def sign(self, message: str) -> dict[str, str]:
        data = message.encode()
        if len(data) > MAX_PLAINTEXT:
            raise ValidationError(f"message must be at most {MAX_PLAINTEXT} bytes")
        return {"signature": _b64(self._config.signing_key.sign(data)), "key_id": self._config.signing_key_id}

    def verify(self, message: str, signature: str, key_id: str | None) -> bool:
        """With a key_id, only that key is tried; without one, every accepted key is (current and previous)."""
        if key_id is None:
            keys = list(self._config.verification_keys.values())
        else:
            key = self._config.verification_keys.get(key_id)
            keys = [key] if key else []
        raw_signature, data = _unb64(signature), message.encode()
        for key in keys:
            try:
                key.verify(raw_signature, data)
                return True
            except InvalidSignature:
                pass
        return False


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _unb64(text: str) -> bytes:
    try:
        return base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError):
        raise ValidationError("expected standard base64") from None
