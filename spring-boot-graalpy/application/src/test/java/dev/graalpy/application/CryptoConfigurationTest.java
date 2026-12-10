package dev.graalpy.application;

import dev.graalpy.core.PythonRuntime;
import dev.graalpy.core.Settings;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** Keys are optional (like `cryptography`, the library needs none); keys that are set but wrong stop the boot. */
class CryptoConfigurationTest {
    static final String SIGNING_KEY = "a/cve5tMZyKFv56oDNfLpgdDdk7Afnn4Kjj3M6cV0hU=";
    /** Verified claims as Spring Security would hand them over (this test calls the runtime directly). */
    static final String CALLER = "{\"sub\":\"1\",\"scope\":\"crypto:use\"}";

    @Test
    void bootsWithoutKeysAndOnlyTheFeaturesThatNeedThemAnswer503() {
        try (var python = boot(Map.of())) {
            assertThat(python.handle("GET", "/crypto/self-test", null, null).body()).doesNotContain("false");
            assertThat(python.handle("POST", "/crypto/passwords/hash", null, "{\"password\":\"s3cret-pass\"}", CALLER).status())
                    .isEqualTo(200);
            var encrypt = python.handle("POST", "/crypto/encrypt", null, "{\"plaintext\":\"x\"}", CALLER);
            assertThat(encrypt.status()).isEqualTo(503);
            assertThat(encrypt.body()).contains("CRYPTO_FERNET_KEYS");
            assertThat(python.handle("POST", "/crypto/sign", null, "{\"message\":\"x\"}", CALLER).status()).isEqualTo(503);
            // no identity: Python refuses on its own, even though Java is not in front of it here
            assertThat(python.handle("POST", "/crypto/encrypt", null, "{\"plaintext\":\"x\"}").status()).isEqualTo(401);
        }
    }

    @Test
    void refusesToBootWithAMalformedKeyWithoutPrintingIt() {
        String badKey = "not-a-real-fernet-key-but-a-secret-anyway";
        assertThatThrownBy(() -> boot(Map.of("crypto.fernet.keys", badKey, "crypto.signing.private-key", SIGNING_KEY)))
                .rootCause().hasMessageContaining("'crypto.fernet.keys' must hold Fernet keys")
                .hasMessageNotContaining(badKey);
    }

    @Test
    void refusesToBootWithPasswordCostBelowTheMinimum() {
        assertThatThrownBy(() -> boot(Map.of("crypto.passwords.memory-kib", "1024")))
                .rootCause().hasMessageContaining("memory-kib >= 19456");
    }

    private static PythonRuntime boot(Map<String, String> settings) {
        return new PythonRuntime(1, Duration.ofSeconds(5), 0, null, new MapSettings(settings));
    }

    record MapSettings(Map<String, String> values) implements Settings {
        @Override
        public String get(String name) { return values.get(name); }
    }
}
