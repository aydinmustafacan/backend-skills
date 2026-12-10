package dev.graalpy.application;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;

import java.time.Instant;
import java.util.Date;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Java authenticates (three filter chains, JWT validated in each), Python authorizes (@public, @requires,
 * ownership). Tokens are signed with the test issuer's key: see Tokens and src/test/resources/config.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {"python.store=memory", "python.warmup.rounds=1"})
class SecurityTest {
    @Value("${local.server.port}") int port;
    Http anonymous;

    @BeforeEach
    void setUp() { anonymous = new Http(port); }

    // ---- chain 2: /api/** needs a valid token --------------------------------------------------------------

    @Test
    void protectedRoutesNeedAToken() {
        assertThat(anonymous.get("/todos").status()).isEqualTo(401);
        assertThat(anonymous.post("/baskets/1/checkout", null).status()).isEqualTo(401);
        assertThat(anonymous.get("/no-such-route").status()).isEqualTo(401); // no route discovery without a token
    }

    @Test
    void invalidTokensAreRejectedBeforePythonRuns() throws Exception {
        assertThat(anonymous.as("not.a.jwt").get("/todos").status()).isEqualTo(401);
        assertThat(anonymous.as(Tokens.forged(1)).get("/todos").status()).isEqualTo(401);
        assertThat(anonymous.as(Tokens.custom(1, c -> c.expirationTime(Date.from(Instant.now().minusSeconds(120)))))
                .get("/todos").status()).isEqualTo(401);
        assertThat(anonymous.as(Tokens.custom(1, c -> c.issuer("https://evil.example"))).get("/todos").status()).isEqualTo(401);
        assertThat(anonymous.as(Tokens.custom(1, c -> c.audience("another-api"))).get("/todos").status()).isEqualTo(401);
        assertThat(anonymous.as(Tokens.user(1)).get("/todos").status()).isEqualTo(200);
    }

    // ---- chain 1: @public routes -----------------------------------------------------------------------------

    @Test
    void publicRoutesAreOpenButAPresentedTokenMustStillBeValid() throws Exception {
        assertThat(anonymous.get("/items").status()).isEqualTo(200);
        assertThat(anonymous.get("/crypto/signing-keys").status()).isEqualTo(200);
        assertThat(anonymous.as(Tokens.forged(1)).get("/items").status()).isEqualTo(401);
        // public is per method: writing to the catalog is not
        assertThat(anonymous.post("/items", "{\"name\":\"Tea\",\"unit_price\":1.0}").status()).isEqualTo(401);
    }

    // ---- chain 3: nothing outside /api --------------------------------------------------------------------

    @Test
    void everythingOutsideTheApiIsDenied() {
        assertThat(anonymous.raw("GET", "/", null).status()).isIn(401, 403);
        assertThat(anonymous.as(Tokens.admin()).raw("GET", "/actuator", null).status()).isIn(401, 403);
    }

    // ---- Python: scopes, roles, ownership ----------------------------------------------------------------

    @Test
    void scopesAndRolesAreEnforcedInPython() {
        var readOnly = anonymous.as(Tokens.custom(7, c -> c.claim("scope", "todos:read")));
        assertThat(readOnly.get("/todos").status()).isEqualTo(200);
        var refused = readOnly.post("/todos", "{\"title\":\"x\"}");
        assertThat(refused.status()).isEqualTo(403);
        assertThat(refused.body()).contains("todos:write");

        var user = anonymous.as(Tokens.user(7));
        assertThat(user.post("/items", "{\"name\":\"Tea\",\"unit_price\":1.0}").status()).isEqualTo(403); // not admin
        assertThat(anonymous.as(Tokens.admin()).post("/items", "{\"name\":\"Tea\",\"unit_price\":1.0}").status()).isEqualTo(201);
        assertThat(user.get("/users").status()).isEqualTo(403);
    }

    @Test
    void usersOnlyReachTheirOwnData() {
        var alice = anonymous.as(Tokens.user(10));
        var bob = anonymous.as(Tokens.user(11));

        // the owner comes from the token when it is not given
        var todo = alice.post("/todos", "{\"title\":\"Alice's secret\"}");
        assertThat(todo.status()).isEqualTo(201);
        assertThat(todo.body()).contains("\"owner_id\": 10");
        String id = todo.body().replaceAll(".*\"id\": (\\d+).*", "$1");

        assertThat(bob.post("/todos", "{\"owner_id\":10,\"title\":\"planted\"}").status()).isEqualTo(403);
        assertThat(bob.get("/todos?owner_id=10").status()).isEqualTo(403);
        assertThat(bob.get("/todos").body()).doesNotContain("Alice's secret");   // a list is only your own
        assertThat(bob.get("/todos/" + id).status()).isEqualTo(404);              // does not reveal it exists
        assertThat(bob.post("/todos/" + id + "/complete", null).status()).isEqualTo(404);
        assertThat(bob.send("DELETE", "/todos/" + id, null).status()).isEqualTo(404);
        assertThat(alice.get("/todos/" + id).status()).isEqualTo(200);

        assertThat(bob.get("/baskets/10").status()).isEqualTo(403);
        assertThat(bob.post("/baskets/10/checkout", null).status()).isEqualTo(403);
        assertThat(alice.get("/baskets/10").status()).isEqualTo(200);
        assertThat(bob.get("/users/10").status()).isEqualTo(403);

        var admin = anonymous.as(Tokens.admin());
        assertThat(admin.get("/todos/" + id).status()).isEqualTo(200);
        assertThat(admin.get("/baskets/10").status()).isEqualTo(200);
        assertThat(admin.get("/todos?owner_id=10").body()).contains("Alice's secret");
    }

    @Test
    void aTokenWithoutANumericUserIdCannotOwnAnything() {
        var service = anonymous.as(Tokens.custom(0, c -> c.subject("svc-reporting")));
        assertThat(service.get("/todos").status()).isEqualTo(403);
        assertThat(service.get("/baskets/1").status()).isEqualTo(403);
    }
}
