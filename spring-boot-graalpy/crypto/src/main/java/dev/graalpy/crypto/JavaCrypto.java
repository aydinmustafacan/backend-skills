package dev.graalpy.crypto;

import org.bouncycastle.crypto.digests.SHA256Digest;
import org.bouncycastle.crypto.generators.Argon2BytesGenerator;
import org.bouncycastle.crypto.generators.HKDFBytesGenerator;
import org.bouncycastle.crypto.params.Argon2Parameters;
import org.bouncycastle.crypto.params.HKDFParameters;
import org.graalvm.polyglot.HostAccess;

import javax.crypto.AEADBadTagException;
import javax.crypto.BadPaddingException;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import java.util.Base64;

/**
 * Cryptographic primitives for Python, run by the JDK (JCA) and Bouncy Castle instead of OpenSSL bindings.
 *
 * <p>Python reaches this class through {@code java.type("dev.graalpy.crypto.JavaCrypto")}, which only works
 * because {@code META-INF/graalpy-host-classes} lists it; only the {@link HostAccess.Export} methods are
 * visible. The Python package {@code crypto} wraps them in an API shaped like {@code cryptography}'s.
 *
 * <p>Like {@code DocumentStore}, the boundary is deliberately narrow and stateless: every byte string crosses
 * as standard Base64 text (Python {@code bytes} and Java {@code byte[]} do not convert into each other), and an
 * expected failure, such as a wrong authentication tag, is returned as {@code null}/{@code false} instead of
 * thrown, so no Java exception type leaks into Python. Arguments are validated in Python first.
 */
public final class JavaCrypto {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder B64 = Base64.getEncoder();
    private static final Base64.Decoder UNB64 = Base64.getDecoder();
    /** DER prefixes that turn a raw 32-byte Ed25519 key into PKCS#8 / X.509 form (RFC 8410). */
    private static final byte[] ED25519_PKCS8 = hex("302e020100300506032b657004220420");
    private static final byte[] ED25519_X509 = hex("302a300506032b6570032100");
    private static final int AEAD_TAG_BITS = 128;

    private JavaCrypto() {}

    @HostAccess.Export
    public static String randomBytes(int length) {
        byte[] out = new byte[length];
        RANDOM.nextBytes(out);
        return b64(out);
    }

    // ---- AEAD: ciphertext is followed by the 16-byte tag, as in Python's cryptography --------------------

    @HostAccess.Export
    public static String aesGcmEncrypt(String key, String nonce, String data, String aad) {
        return aead("AES/GCM/NoPadding", "AES", new GCMParameterSpec(AEAD_TAG_BITS, unb64(nonce)),
                Cipher.ENCRYPT_MODE, key, data, aad);
    }

    /** The plaintext, or {@code null} if the key, nonce, data or associated data do not authenticate. */
    @HostAccess.Export
    public static String aesGcmDecrypt(String key, String nonce, String data, String aad) {
        return aead("AES/GCM/NoPadding", "AES", new GCMParameterSpec(AEAD_TAG_BITS, unb64(nonce)),
                Cipher.DECRYPT_MODE, key, data, aad);
    }

    @HostAccess.Export
    public static String chaCha20Poly1305Encrypt(String key, String nonce, String data, String aad) {
        return aead("ChaCha20-Poly1305", "ChaCha20", new IvParameterSpec(unb64(nonce)),
                Cipher.ENCRYPT_MODE, key, data, aad);
    }

    /** The plaintext, or {@code null} if it does not authenticate. */
    @HostAccess.Export
    public static String chaCha20Poly1305Decrypt(String key, String nonce, String data, String aad) {
        return aead("ChaCha20-Poly1305", "ChaCha20", new IvParameterSpec(unb64(nonce)),
                Cipher.DECRYPT_MODE, key, data, aad);
    }

    private static String aead(String transformation, String keyAlgorithm, java.security.spec.AlgorithmParameterSpec params,
                               int mode, String key, String data, String aad) {
        try {
            Cipher cipher = Cipher.getInstance(transformation);
            cipher.init(mode, new SecretKeySpec(unb64(key), keyAlgorithm), params);
            if (aad != null) cipher.updateAAD(unb64(aad));
            return b64(cipher.doFinal(unb64(data)));
        } catch (AEADBadTagException e) {
            return null;
        } catch (GeneralSecurityException e) {
            throw new IllegalArgumentException(e.getMessage(), e);
        }
    }

    // ---- AES-CBC with PKCS#7 padding: only what Fernet needs (it authenticates with HMAC itself) ---------

    @HostAccess.Export
    public static String aesCbcEncrypt(String key, String iv, String data) {
        return aesCbc(Cipher.ENCRYPT_MODE, key, iv, data);
    }

    /** The plaintext, or {@code null} on bad padding. */
    @HostAccess.Export
    public static String aesCbcDecrypt(String key, String iv, String data) {
        return aesCbc(Cipher.DECRYPT_MODE, key, iv, data);
    }

    private static String aesCbc(int mode, String key, String iv, String data) {
        try {
            Cipher cipher = Cipher.getInstance("AES/CBC/PKCS5Padding"); // PKCS5Padding is PKCS#7 for AES
            cipher.init(mode, new SecretKeySpec(unb64(key), "AES"), new IvParameterSpec(unb64(iv)));
            return b64(cipher.doFinal(unb64(data)));
        } catch (BadPaddingException e) {
            return null;
        } catch (GeneralSecurityException e) {
            throw new IllegalArgumentException(e.getMessage(), e);
        }
    }

    // ---- Ed25519 with raw 32-byte keys (cryptography's from_private_bytes / public_bytes(Raw)) -----------

    @HostAccess.Export
    public static String ed25519PublicKey(String privateKey) {
        try {
            // JCA has no "derive public from private": sign once, then read the key a fresh KeyPair would hold.
            var pkcs8 = new PKCS8EncodedKeySpec(concat(ED25519_PKCS8, unb64(privateKey)));
            var priv = (java.security.interfaces.EdECPrivateKey) KeyFactory.getInstance("Ed25519").generatePrivate(pkcs8);
            var generator = java.security.KeyPairGenerator.getInstance("Ed25519");
            generator.initialize(java.security.spec.NamedParameterSpec.ED25519, new FixedRandom(priv.getBytes().orElseThrow()));
            byte[] x509 = generator.generateKeyPair().getPublic().getEncoded();
            return b64(Arrays.copyOfRange(x509, ED25519_X509.length, x509.length));
        } catch (GeneralSecurityException e) {
            throw new IllegalArgumentException(e.getMessage(), e);
        }
    }

    @HostAccess.Export
    public static String ed25519Sign(String privateKey, String data) {
        try {
            Signature signature = Signature.getInstance("Ed25519");
            signature.initSign(KeyFactory.getInstance("Ed25519")
                    .generatePrivate(new PKCS8EncodedKeySpec(concat(ED25519_PKCS8, unb64(privateKey)))));
            signature.update(unb64(data));
            return b64(signature.sign());
        } catch (GeneralSecurityException e) {
            throw new IllegalArgumentException(e.getMessage(), e);
        }
    }

    @HostAccess.Export
    public static boolean ed25519Verify(String publicKey, String signatureBytes, String data) {
        try {
            Signature signature = Signature.getInstance("Ed25519");
            signature.initVerify(KeyFactory.getInstance("Ed25519")
                    .generatePublic(new X509EncodedKeySpec(concat(ED25519_X509, unb64(publicKey)))));
            signature.update(unb64(data));
            return signature.verify(unb64(signatureBytes));
        } catch (java.security.SignatureException e) {
            return false; // malformed signature
        } catch (GeneralSecurityException e) {
            throw new IllegalArgumentException(e.getMessage(), e);
        }
    }

    // ---- Key derivation -----------------------------------------------------------------------------------

    /**
     * HKDF-SHA256 (RFC 5869), from Bouncy Castle: the JDK only has HKDF from Java 25 ({@code javax.crypto.KDF}), and
     * this app runs on 17, 21 and 25. A null salt means the RFC's default, a string of zero bytes.
     */
    @HostAccess.Export
    public static String hkdfSha256(String inputKey, String salt, String info, int length) {
        var generator = new HKDFBytesGenerator(new SHA256Digest());
        generator.init(new HKDFParameters(unb64(inputKey), salt == null ? null : unb64(salt), unb64(info)));
        byte[] out = new byte[length];
        generator.generateBytes(out, 0, length);
        return b64(out);
    }

    /** Argon2id (RFC 9106), from Bouncy Castle: the JDK has no memory-hard password hash. */
    @HostAccess.Export
    public static String argon2id(String password, String salt, int iterations, int memoryKiB, int parallelism,
                                  int length) {
        var generator = new Argon2BytesGenerator();
        generator.init(new Argon2Parameters.Builder(Argon2Parameters.ARGON2_id)
                .withVersion(Argon2Parameters.ARGON2_VERSION_13)
                .withSalt(unb64(salt)).withIterations(iterations).withMemoryAsKB(memoryKiB)
                .withParallelism(parallelism).build());
        byte[] out = new byte[length];
        generator.generateBytes(unb64(password), out);
        return b64(out);
    }

    /** Constant-time comparison of two Base64 byte strings. */
    @HostAccess.Export
    public static boolean constantTimeEquals(String a, String b) {
        return MessageDigest.isEqual(unb64(a), unb64(b));
    }

    // ---- helpers ------------------------------------------------------------------------------------------

    private static String b64(byte[] bytes) { return B64.encodeToString(bytes); }

    private static byte[] unb64(String text) { return UNB64.decode(text); }

    private static byte[] concat(byte[] a, byte[] b) {
        byte[] out = Arrays.copyOf(a, a.length + b.length);
        System.arraycopy(b, 0, out, a.length, b.length);
        return out;
    }

    private static byte[] hex(String hex) { return java.util.HexFormat.of().parseHex(hex); }

    /** Feeds a known seed to KeyPairGenerator so it rebuilds the key pair of an existing private key. */
    private static final class FixedRandom extends SecureRandom {
        private final byte[] seed;

        FixedRandom(byte[] seed) { this.seed = seed; }

        @Override
        public void nextBytes(byte[] bytes) { System.arraycopy(seed, 0, bytes, 0, bytes.length); }
    }
}
