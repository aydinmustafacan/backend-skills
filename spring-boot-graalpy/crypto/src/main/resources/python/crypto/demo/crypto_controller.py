from core import Controller, Request, ValidationError, get, post
from crypto.demo.crypto_service import CryptoService
from security import public, requires


class CryptoController(Controller):
    prefix = "/crypto"

    def __init__(self, crypto: CryptoService):
        self._crypto = crypto

    @public
    @get("/self-test")
    def self_test(self, request: Request):
        return self._crypto.self_test()

    @requires(scopes=("crypto:use",))
    @post("/passwords/hash")
    def hash_password(self, request: Request):
        return {"hash": self._crypto.hash_password(_text(request, "password"))}

    @requires(scopes=("crypto:use",))
    @post("/passwords/verify")
    def verify_password(self, request: Request):
        return self._crypto.verify_password(_text(request, "password"), _text(request, "hash"))

    @requires(scopes=("crypto:use",))
    @post("/encrypt")
    def encrypt(self, request: Request):
        return {"token": self._crypto.encrypt(_text(request, "plaintext"))}

    @requires(scopes=("crypto:use",))
    @post("/decrypt")
    def decrypt(self, request: Request):
        return {"plaintext": self._crypto.decrypt(_text(request, "token"))}

    @requires(scopes=("crypto:use",))
    @post("/rotate")
    def rotate(self, request: Request):
        return {"token": self._crypto.rotate(_text(request, "token"))}

    @public  # public keys, like a JWKS document
    @get("/signing-keys")
    def signing_keys(self, request: Request):
        return {"keys": self._crypto.signing_keys()}

    @requires(scopes=("crypto:use",))
    @post("/sign")
    def sign(self, request: Request):
        return self._crypto.sign(_text(request, "message"))

    @requires(scopes=("crypto:use",))
    @post("/verify")
    def verify(self, request: Request):
        key_id = request.json().get("key_id")
        if key_id is not None and not isinstance(key_id, str):
            raise ValidationError("'key_id' must be a string")
        return {"valid": self._crypto.verify(_text(request, "message"), _text(request, "signature"), key_id)}


def _text(request: Request, name: str) -> str:
    value = request.json(name)[name]
    if not isinstance(value, str):
        raise ValidationError(f"'{name}' must be a string")
    return value
