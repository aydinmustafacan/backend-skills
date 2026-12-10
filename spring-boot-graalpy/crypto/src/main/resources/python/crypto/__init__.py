"""A `cryptography`-shaped API whose primitives run on the JVM instead of OpenSSL.

`cryptography`, `argon2-cffi`, `PyNaCl` and friends are native CPython extensions: under GraalPy they need
native access and platform-specific binaries, which a plain fat jar on a stock JDK cannot carry. This package
keeps their API, so code reads the same, and delegates each primitive to dev.graalpy.crypto.JavaCrypto
(the JDK's JCA, plus Bouncy Castle for Argon2):

    from crypto.fernet import Fernet                       # cryptography.fernet
    from crypto.aead import AESGCM, ChaCha20Poly1305        # cryptography.hazmat.primitives.ciphers.aead
    from crypto.ed25519 import Ed25519PrivateKey           # cryptography.hazmat.primitives.asymmetric.ed25519
    from crypto.kdf import HKDF                            # cryptography.hazmat.primitives.kdf.hkdf
    from crypto.passwords import PasswordHasher            # argon2.PasswordHasher
    from crypto.exceptions import InvalidSignature, InvalidTag

Outputs are byte-for-byte compatible with those libraries (see crypto.demo.known_answers). Hashing, HMAC
and randomness need no bridge at all: GraalPy's own hashlib, hmac and secrets already run on the JVM.
"""
