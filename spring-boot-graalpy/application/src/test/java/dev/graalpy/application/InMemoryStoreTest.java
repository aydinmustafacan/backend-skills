package dev.graalpy.application;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

/** python.store=memory: no database at all, data in a Python dict inside a single context. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {"python.store=memory", "python.warmup.rounds=1"})
class InMemoryStoreTest {
    @Value("${local.server.port}") int port;

    @Test
    void worksWithoutMongo() {
        var http = new Http(port, Tokens.user(1));
        assertThat(http.post("/todos", "{\"owner_id\":1,\"title\":\"Tea\",\"tags\":[\"shopping\"]}").status()).isEqualTo(201);
        assertThat(http.post("/baskets/1/checkout", null).status()).isEqualTo(200);
        assertThat(http.get("/todos?owner_id=1").body()).contains("Pick up order #1 (1 items, 0.00)");
    }
}
