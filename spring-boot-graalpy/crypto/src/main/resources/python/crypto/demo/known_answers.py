"""Known-answer tests: every expected value below was produced on CPython by the real `cryptography` 51
and `argon2-cffi` 25. Matching them proves the Java-backed versions are byte-for-byte compatible."""
import base64

from crypto.aead import AESGCM, ChaCha20Poly1305
from crypto.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from crypto.exceptions import InvalidTag
from crypto.fernet import Fernet
from crypto.kdf import HKDF, SHA256
from crypto._host import JavaCrypto, b64, unb64

_d = base64.b64decode
KEY, NONCE, MESSAGE, AAD = bytes(range(32)), bytes(range(100, 112)), b"attack at dawn", b"header"


def _aesgcm() -> bool:
    expected = _d("KW+qBxqCdv9KQjuJrQtnjF/GXyZ+EvthMRhkeo44")
    aead = AESGCM(KEY)
    try:
        aead.decrypt(NONCE, expected, b"other header")
        return False
    except InvalidTag:
        pass
    return aead.encrypt(NONCE, MESSAGE, AAD) == expected and aead.decrypt(NONCE, expected, AAD) == MESSAGE


def _chacha() -> bool:
    expected = _d("VWXPq/vOVjOP/nEeheehPpRDsb3hRSd0vVVKFZyG")
    aead = ChaCha20Poly1305(KEY)
    return aead.encrypt(NONCE, MESSAGE, AAD) == expected and aead.decrypt(NONCE, expected, AAD) == MESSAGE


def _ed25519() -> bool:
    key = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    signature = key.sign(MESSAGE)
    Ed25519PublicKey.from_public_bytes(_d("A6EHv/POEL4dcN0Y50vAmWfk1jCbpQ1fHdyGZBJVMbg=")).verify(signature, MESSAGE)
    return (key.public_key().public_bytes_raw() == _d("A6EHv/POEL4dcN0Y50vAmWfk1jCbpQ1fHdyGZBJVMbg=")
            and signature == _d("Q9RWN0OHWy0T3iu3GVcQMByVlz8pkze/QZLcoLCvFg/yWO/fNU8vnaQfIDqiVRGpBq9AsYOaeNbL4x6iZqjoBw=="))


def _hkdf() -> bool:
    return HKDF(SHA256(), 42, b"salt", b"info").derive(b"input key material") == _d(
        "8YQMHziMj8epE3xWE2CWLaBQ3lFnLw18n+4/8VwlH+yVKxFnznSkOSm/")


def _argon2id() -> bool:
    raw = unb64(JavaCrypto.argon2id(b64(b"hunter2"), b64(b"saltsaltsaltsalt"), 1, 1024, 1, 32))
    return raw == _d("TG3TNh0UlIp7ZkGKbHzVmoKy3QnTx9+peBju9GgIUrQ=")


def _fernet() -> bool:
    token = ("gAAAAABrGxEysskxQndVbpkuqHzVgGFGbjeUEbYAN03IXGFkLosAH4OqSZBlqOwiC6ylcQKNztAHq1XtVcV1ej8CI8Nj"
             "VJf3BnFZi6CU1PONUBeNrYU6K6A=")
    f = Fernet(b"ZmFrZWZlcm5ldGtleWZvcnRlc3RzMDEyMzQ1Njc4OTA=")
    return f.decrypt(token) == b"hello from CPython" and f.decrypt(f.encrypt(b"round trip")) == b"round trip"


# A hash made by argon2-cffi's defaults (m=64 MiB, t=3, p=4) on CPython: costly, so it is checked by the
# /crypto/passwords/verify endpoint test rather than here (the self-test also runs during warm-up).
ARGON2_CFFI_HASH = "$argon2id$v=19$m=65536,t=3,p=4$pWvoPHDXee+f6U3zsDs8bQ$CzHH0hRVhTptIvBh46yDHBIab+TneKtC4tGr6glwC9s"

CHECKS = {"aesgcm": _aesgcm, "chacha20poly1305": _chacha, "ed25519": _ed25519, "hkdf": _hkdf,
          "argon2id": _argon2id, "fernet": _fernet}


def run() -> dict[str, bool]:
    return {name: check() for name, check in CHECKS.items()}
