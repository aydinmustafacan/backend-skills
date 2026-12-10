package dev.graalpy.application;

import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.spec.PKCS8EncodedKeySpec;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.Date;
import java.util.List;
import java.util.function.UnaryOperator;

/**
 * Test tokens, signed like an identity provider would, with the key the app trusts in tests: jwt/private.pem, which
 * the build generates onto the test classpath (application:generateTestJwtKeys).
 */
final class Tokens {
    static final String ISSUER = "https://issuer.test.invalid";
    static final String AUDIENCE = "graalpy-api";
    static final String USER_SCOPES = "users:read users:write todos:read todos:write shopping:read shopping:write crypto:use";
    private static final PrivateKey KEY = load("/jwt/private.pem");

    private Tokens() {}

    /** A regular user whose user id is {@code id}, with every scope. */
    static String user(long id) { return sign(claims(String.valueOf(id), USER_SCOPES, List.of()).build(), KEY); }

    /** An operator with the admin role and every scope. */
    static String admin() { return sign(claims("ops-1", USER_SCOPES, List.of("admin")).build(), KEY); }

    /** A user token with something changed, e.g. {@code custom(1, c -> c.claim("scope", "todos:read"))}. */
    static String custom(long id, UnaryOperator<JWTClaimsSet.Builder> change) {
        return sign(change.apply(claims(String.valueOf(id), USER_SCOPES, List.of())).build(), KEY);
    }

    /** A well-formed token signed by a key the app does not trust. */
    static String forged(long id) throws Exception {
        var generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return sign(claims(String.valueOf(id), USER_SCOPES, List.of("admin")).build(), generator.generateKeyPair().getPrivate());
    }

    private static JWTClaimsSet.Builder claims(String subject, String scope, List<String> roles) {
        Instant now = Instant.now();
        return new JWTClaimsSet.Builder().issuer(ISSUER).audience(AUDIENCE).subject(subject)
                .claim("scope", scope).claim("roles", roles)
                .issueTime(Date.from(now)).expirationTime(Date.from(now.plus(5, ChronoUnit.MINUTES)));
    }

    private static String sign(JWTClaimsSet claims, PrivateKey key) {
        try {
            var jwt = new SignedJWT(new JWSHeader(JWSAlgorithm.RS256), claims);
            jwt.sign(new RSASSASigner(key));
            return jwt.serialize();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private static PrivateKey load(String resource) {
        try (InputStream in = Tokens.class.getResourceAsStream(resource)) {
            String pem = new String(in.readAllBytes(), StandardCharsets.UTF_8)
                    .replaceAll("-----[A-Z ]+-----", "").replaceAll("\\s", "");
            return KeyFactory.getInstance("RSA").generatePrivate(new PKCS8EncodedKeySpec(Base64.getDecoder().decode(pem)));
        } catch (IOException | java.security.GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }
}
