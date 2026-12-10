"""crypto: a library module plus demo endpoints.

Other modules depend on it in Gradle (`api(project(":crypto"))`), list "crypto" in DEPENDS and inject
CryptoConfig, or import the primitives directly (`from crypto.fernet import Fernet`)."""
from crypto.config import CryptoConfig
from crypto.demo.crypto_controller import CryptoController
from crypto.demo.crypto_service import CryptoService

DEPENDS = ("core", "security")


def configure(container):
    container.bind(CryptoConfig).bind(CryptoService).bind(CryptoController)


CONTROLLERS = (CryptoController,)

# The self-test exercises every Java-backed primitive with built-in test keys, so warm-up needs no
# configuration. No password hashing here: Argon2 is slow on purpose.
WARMUP = (
    ("GET", "/crypto/self-test", None),
)
