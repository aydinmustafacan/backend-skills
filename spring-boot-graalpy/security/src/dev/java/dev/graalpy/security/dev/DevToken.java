package dev.graalpy.security.dev;

import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyFactory;
import java.security.spec.PKCS8EncodedKeySpec;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Arrays;
import java.util.Base64;
import java.util.Date;
import java.util.List;

/**
 * Development only (its own source set, never in the jar): prints a 1-hour JWT signed by the dev key pair the
 * build generates into security/build/dev-jwt/,
 * which {@code bootRun} trusts. In production, tokens come from your identity provider.
 *
 * <pre>./gradlew -q :security:devToken --args="1 'todos:read todos:write' admin"</pre>
 */
public final class DevToken {
    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.err.println("usage: devToken --args=\"<user id> '<space-separated scopes>' [comma-separated roles]\"");
            System.exit(2);
        }
        String pem = Files.readString(Path.of(System.getProperty("dev.key")))
                .replaceAll("-----[A-Z ]+-----", "").replaceAll("\\s", "");
        var key = KeyFactory.getInstance("RSA").generatePrivate(new PKCS8EncodedKeySpec(Base64.getDecoder().decode(pem)));
        Instant now = Instant.now();
        var claims = new JWTClaimsSet.Builder()
                .issuer("https://dev.issuer.invalid").audience("graalpy-api").subject(args[0])
                .claim("scope", args[1])
                .claim("roles", args.length > 2 ? Arrays.asList(args[2].split(",")) : List.of())
                .issueTime(Date.from(now)).expirationTime(Date.from(now.plus(1, ChronoUnit.HOURS)))
                .build();
        var jwt = new SignedJWT(new JWSHeader(JWSAlgorithm.RS256), claims);
        jwt.sign(new RSASSASigner(key));
        System.out.println(jwt.serialize());
    }
}
