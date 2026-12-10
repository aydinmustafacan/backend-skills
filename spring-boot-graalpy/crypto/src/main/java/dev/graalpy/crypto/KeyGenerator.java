package dev.graalpy.crypto;

import java.security.SecureRandom;
import java.util.Base64;

/**
 * Prints a fresh set of keys for the crypto module as environment variables:
 * {@code ./gradlew -q :crypto:generateKeys}. Put them in your secret store, not in the repository.
 *
 * <p>To rotate: prepend the new Fernet key to CRYPTO_FERNET_KEYS (keep the old ones after it); for signing,
 * move the old public key into CRYPTO_SIGNING_PREVIOUS_PUBLIC_KEYS and set the new private key.
 */
public final class KeyGenerator {
    private KeyGenerator() {}

    public static void main(String[] args) {
        var random = new SecureRandom();
        byte[] fernet = new byte[32], signing = new byte[32];
        random.nextBytes(fernet);
        random.nextBytes(signing);
        String privateKey = Base64.getEncoder().encodeToString(signing);
        System.out.println("CRYPTO_FERNET_KEYS=" + Base64.getUrlEncoder().encodeToString(fernet));
        System.out.println("CRYPTO_SIGNING_PRIVATE_KEY=" + privateKey);
        System.out.println("# public key, for CRYPTO_SIGNING_PREVIOUS_PUBLIC_KEYS after the next rotation: "
                + JavaCrypto.ed25519PublicKey(privateKey));
    }
}
