package dev.graalpy.application;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * The crypto module: a cryptography-like Python API running on JCA + Bouncy Castle, on a stock JDK, with keys
 * from configuration (src/test/resources/config/application.properties). Fixtures marked "CPython" were made
 * by the real `cryptography` / `argon2-cffi` with the *older* keys configured there, so they also cover rotation.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {"python.store=memory", "python.warmup.rounds=1"})
class CryptoTest {
    /** CPython: Fernet("ZmFrZWZl...") — the second (older) key in crypto.fernet.keys. */
    static final String CPYTHON_FERNET_TOKEN = "gAAAAABrGxEysskxQndVbpkuqHzVgGFGbjeUEbYAN03IXGFkLosAH4OqSZBlqOwiC6ylcQKNztAHq1XtVcV1ej8CI8NjVJf3BnFZi6CU1PONUBeNrYU6K6A=";
    /** CPython: Ed25519 key whose public half is in crypto.signing.previous-public-keys, signing "attack at dawn". */
    static final String CPYTHON_SIGNATURE = "Q9RWN0OHWy0T3iu3GVcQMByVlz8pkze/QZLcoLCvFg/yWO/fNU8vnaQfIDqiVRGpBq9AsYOaeNbL4x6iZqjoBw==";
    /** CPython: argon2-cffi PasswordHasher().hash("correct horse"), its default cost (m=64 MiB, t=3, p=4). */
    static final String CPYTHON_ARGON2_HASH = "$argon2id$v=19$m=65536,t=3,p=4$pWvoPHDXee+f6U3zsDs8bQ$CzHH0hRVhTptIvBh46yDHBIab+TneKtC4tGr6glwC9s";

    @Value("${local.server.port}") int port;
    Http http;

    @BeforeEach
    void setUp() { http = new Http(port, Tokens.user(1)); }

    @Test
    void matchesCPythonCryptographyByteForByte() {
        var reply = http.get("/crypto/self-test");
        assertThat(reply.status()).isEqualTo(200);
        assertThat(reply.body()).doesNotContain("false")
                .contains("\"aesgcm\": true", "\"chacha20poly1305\": true", "\"ed25519\": true", "\"hkdf\": true",
                        "\"argon2id\": true", "\"fernet\": true");
    }

    @Test
    void verifiesAnArgon2CffiHashAndAsksForARehashAtTheConfiguredCost() {
        assertThat(verifyPassword("correct horse", CPYTHON_ARGON2_HASH))
                .contains("\"valid\": true").contains("\"needs_rehash\": true");
        assertThat(verifyPassword("wrong horse", CPYTHON_ARGON2_HASH)).contains("\"valid\": false");
    }

    @Test
    void hashesPasswordsAtTheConfiguredCost() {
        String hash = field(http.post("/crypto/passwords/hash", "{\"password\":\"s3cret-pass\"}").body(), "hash");
        assertThat(hash).startsWith("$argon2id$v=19$m=19456,t=2,p=1$");
        assertThat(verifyPassword("s3cret-pass", hash)).contains("\"valid\": true").contains("\"needs_rehash\": false");
        assertThat(http.post("/crypto/passwords/hash", "{\"password\":\"short\"}").status()).isEqualTo(400);
    }

    @Test
    void encryptsWithTheConfiguredKeyAndRejectsTamperedTokens() {
        String token = field(http.post("/crypto/encrypt", "{\"plaintext\":\"top secret\"}").body(), "token");
        assertThat(decrypt(token).body()).contains("\"plaintext\": \"top secret\"");

        // flip one bit of the ciphertext itself (editing a base64 character could touch only padding bits)
        byte[] raw = java.util.Base64.getUrlDecoder().decode(token);
        raw[30] ^= 0x01;
        String tampered = java.util.Base64.getUrlEncoder().encodeToString(raw);
        assertThat(decrypt(tampered).status()).isEqualTo(400);
        assertThat(http.post("/crypto/encrypt", "{\"key\":\"ignored\"}").status()).isEqualTo(400); // no key from requests
    }

    @Test
    void oldKeysStillDecryptAndRotateMovesTokensToTheNewestKey() {
        assertThat(decrypt(CPYTHON_FERNET_TOKEN).body()).contains("\"plaintext\": \"hello from CPython\"");

        String rotated = field(http.post("/crypto/rotate", "{\"token\":\"" + CPYTHON_FERNET_TOKEN + "\"}").body(), "token");
        assertThat(rotated).isNotEqualTo(CPYTHON_FERNET_TOKEN);
        assertThat(decrypt(rotated).body()).contains("\"plaintext\": \"hello from CPython\"");
    }

    @Test
    void signsWithTheCurrentKeyAndStillAcceptsThePreviousOne() {
        var signed = http.post("/crypto/sign", "{\"message\":\"hello\"}").body();
        String signature = field(signed, "signature"), keyId = field(signed, "key_id");
        assertThat(verify("hello", signature, keyId)).contains("\"valid\": true");
        assertThat(verify("hellO", signature, keyId)).contains("\"valid\": false");
        assertThat(verify("hello", signature, "no-such-key")).contains("\"valid\": false");

        // a signature made by the previous key, before the rotation, without a key id
        assertThat(verify("attack at dawn", CPYTHON_SIGNATURE, null)).contains("\"valid\": true");

        var keys = http.get("/crypto/signing-keys").body();
        assertThat(keys).contains("\"key_id\": \"" + keyId + "\"", "A6EHv/POEL4dcN0Y50vAmWfk1jCbpQ1fHdyGZBJVMbg=")
                .doesNotContain("a/cve5tMZyKFv56oDNfLpgdDdk7Afnn4Kjj3M6cV0hU="); // never the private key
    }

    private String verifyPassword(String password, String hash) {
        return http.post("/crypto/passwords/verify", "{\"password\":\"" + password + "\",\"hash\":\"" + hash + "\"}").body();
    }

    private Http.Reply decrypt(String token) {
        return http.post("/crypto/decrypt", "{\"token\":\"" + token + "\"}");
    }

    private String verify(String message, String signature, String keyId) {
        return http.post("/crypto/verify", "{\"message\":\"" + message + "\",\"signature\":\"" + signature + "\""
                + (keyId == null ? "" : ",\"key_id\":\"" + keyId + "\"") + "}").body();
    }

    static String field(String json, String name) {
        Matcher m = Pattern.compile("\"" + name + "\": \"([^\"]*)\"").matcher(json);
        assertThat(m.find()).as("%s in %s", name, json).isTrue();
        return m.group(1);
    }
}
