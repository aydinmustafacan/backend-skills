"""CryptoConfig: the application's keys and cost parameters, read from Settings once, at boot.

The crypto *library* needs none of this, exactly like `cryptography`: Fernet(key), AESGCM(key),
PasswordHasher() take what they need as arguments. CryptoConfig is for code that wants the deployment's keys.
Every key is optional; a feature whose key is missing answers 503 (NotConfiguredError) and everything else
works. A key that is set but malformed stops the boot, since that is a deployment mistake.

    crypto.fernet.keys                    Fernet keys, comma-separated, newest first (rotation)
    crypto.fernet.ttl-seconds             reject tokens older than this
    crypto.signing.private-key            Ed25519 private key, 32 bytes, standard base64
    crypto.signing.previous-public-keys   retired public keys whose signatures are still accepted
    crypto.passwords.memory-kib           Argon2id memory cost (default 19456 = 19 MiB)
    crypto.passwords.iterations           Argon2id passes (default 2)
    crypto.passwords.parallelism          Argon2id lanes (default 1)

In Spring each is also an environment variable: crypto.fernet.keys -> CRYPTO_FERNET_KEYS.
Generate keys with `./gradlew -q :crypto:generateKeys`. Error messages name the setting, never its value.

There are no default keys on purpose: a key generated here would differ per Python context and per restart
(tokens from one request undecryptable in the next, data lost on redeploy), and a built-in fixed key would be
public.
"""
import base64
import binascii
import hashlib

from core import ConfigurationError, NotConfiguredError, Settings
from crypto.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from crypto.fernet import Fernet, MultiFernet
from crypto.passwords import PasswordHasher

_MIN_ARGON2_MEMORY_KIB = 19456  # OWASP minimum for Argon2id with 2 passes


def key_id(public_key: Ed25519PublicKey) -> str:
    """Short, stable id of a public key (like a JWK thumbprint), so verifiers can pick the right key."""
    return base64.urlsafe_b64encode(hashlib.sha256(public_key.public_bytes_raw()).digest()[:8]).decode().rstrip("=")


class CryptoConfig:
    def __init__(self, settings: Settings):
        keys = settings.get_list("crypto.fernet.keys")
        self._fernet = MultiFernet(self._fernet_key(k) for k in keys) if keys else None
        self.fernet_ttl = settings.get_int("crypto.fernet.ttl-seconds")
        if self.fernet_ttl is not None and self.fernet_ttl <= 0:
            raise ConfigurationError("setting 'crypto.fernet.ttl-seconds' must be positive")

        signing = settings.get("crypto.signing.private-key")
        self._signing_key = (self._decode("crypto.signing.private-key", Ed25519PrivateKey.from_private_bytes, signing)
                             if signing else None)
        self.signing_key_id = key_id(self._signing_key.public_key()) if self._signing_key else None
        verification = ([self._signing_key.public_key()] if self._signing_key else []) + [
            self._decode("crypto.signing.previous-public-keys", Ed25519PublicKey.from_public_bytes, k)
            for k in settings.get_list("crypto.signing.previous-public-keys")]
        self.verification_keys: dict[str, Ed25519PublicKey] = {key_id(k): k for k in verification}

        memory = settings.get_int("crypto.passwords.memory-kib", 19456)
        iterations = settings.get_int("crypto.passwords.iterations", 2)
        parallelism = settings.get_int("crypto.passwords.parallelism", 1)
        if memory < _MIN_ARGON2_MEMORY_KIB or iterations < 1 or not 1 <= parallelism <= 16:
            raise ConfigurationError("crypto.passwords.*: need memory-kib >= 19456, iterations >= 1, "
                                     "parallelism 1..16")
        self.password_hasher = PasswordHasher(time_cost=iterations, memory_cost=memory, parallelism=parallelism)

    @property
    def fernet(self) -> MultiFernet:
        if self._fernet is None:
            raise NotConfiguredError("encryption is not configured: set crypto.fernet.keys (CRYPTO_FERNET_KEYS)")
        return self._fernet

    @property
    def signing_key(self) -> Ed25519PrivateKey:
        if self._signing_key is None:
            raise NotConfiguredError("signing is not configured: set crypto.signing.private-key "
                                     "(CRYPTO_SIGNING_PRIVATE_KEY)")
        return self._signing_key

    @staticmethod
    def _fernet_key(key: str) -> Fernet:
        try:
            return Fernet(key)
        except ValueError:
            raise ConfigurationError("setting 'crypto.fernet.keys' must hold Fernet keys "
                                     "(32 bytes, url-safe base64)") from None

    @staticmethod
    def _decode(name: str, factory, encoded: str):
        try:
            return factory(base64.b64decode(encoded, validate=True))
        except (binascii.Error, ValueError):
            raise ConfigurationError(f"setting '{name}' must be 32 bytes in standard base64") from None
