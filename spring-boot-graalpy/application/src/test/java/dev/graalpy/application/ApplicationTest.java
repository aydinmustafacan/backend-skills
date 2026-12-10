package dev.graalpy.application;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.mongodb.MongoDBContainer;

import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.stream.IntStream;

import static org.assertj.core.api.Assertions.assertThat;

/** End to end against a real MongoDB, with a pool of 4 Python contexts sharing it. */
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {"python.warmup.rounds=1", "python.pool.size=4"})
class ApplicationTest {
    @Container @ServiceConnection
    static MongoDBContainer mongo = new MongoDBContainer("mongo:8");

    @Value("${local.server.port}") int port;
    Http http;

    @BeforeEach
    void setUp() { http = new Http(port, Tokens.user(1)); }

    @Test
    void modulesTalkThroughAdaptersAndDataIsShared() {
        var admin = http.as(Tokens.admin());
        assertThat(admin.post("/users", "{\"name\":\"Ada\",\"email\":\"ada@example.com\"}").status()).isEqualTo(201);
        // the unique index answers no matter which context handles the second request
        assertThat(admin.post("/users", "{\"name\":\"Ada\",\"email\":\"ADA@example.com\"}").status()).isEqualTo(409);

        // todos -> ShoppingList port -> general adapter -> shopping basket
        http.post("/todos", "{\"owner_id\":1,\"title\":\"Bread\",\"tags\":[\"shopping\"],\"quantity\":2}");
        var basket = http.post("/baskets/1/items", "{\"name\":\"bread\",\"unit_price\":2.5}");
        assertThat(basket.body()).contains("\"quantity\": 3").contains("\"total\": 7.5");

        // shopping basket -> CheckoutListener port -> general adapter -> todos
        assertThat(http.post("/baskets/1/checkout", null).body()).contains("\"status\": \"checked_out\"");
        assertThat(http.get("/todos?owner_id=1").body()).contains("Pick up order #");
    }

    @Test
    void basketUsesCatalogPriceWhenNoneIsGiven() {
        var admin = http.as(Tokens.admin());
        assertThat(admin.post("/items", "{\"name\":\" Milk \",\"unit_price\":1.2}").status()).isEqualTo(201);
        assertThat(admin.post("/items", "{\"name\":\"milk\",\"unit_price\":1.0}").status()).isEqualTo(409);

        // a shopping todo reaches the basket through the adapter, without a price: the catalog fills it in
        var user5 = http.as(Tokens.user(5));
        user5.post("/todos", "{\"owner_id\":5,\"title\":\"Milk\",\"tags\":[\"shopping\"],\"quantity\":2}");
        assertThat(user5.get("/baskets/5").body()).contains("\"unit_price\": 1.2").contains("\"total\": 2.4");
    }

    @Test
    void concurrentWritesToOneBasketAreNotLost() throws Exception {
        var http = this.http.as(Tokens.user(42));
        var pool = Executors.newFixedThreadPool(16);
        try {
            // 16 parallel "first touches" of a new owner's basket: the partial unique index keeps it to one
            List<Callable<Http.Reply>> opens = IntStream.range(0, 16).<Callable<Http.Reply>>mapToObj(
                    i -> () -> http.get("/baskets/42")).toList();
            assertThat(pool.invokeAll(opens).stream().map(f -> idOf(result(f).body())).distinct()).hasSize(1);

            // 40 parallel read-modify-writes: optimistic locking + retry keeps every one of them
            List<Callable<Http.Reply>> adds = IntStream.range(0, 40).<Callable<Http.Reply>>mapToObj(
                    i -> () -> http.post("/baskets/42/items", "{\"name\":\"apple\",\"quantity\":1,\"unit_price\":0.5}")).toList();
            assertThat(pool.invokeAll(adds)).allSatisfy(f -> assertThat(result(f).status()).isEqualTo(200));
        } finally {
            pool.shutdown();
        }
        assertThat(http.get("/baskets/42").body()).contains("\"quantity\": 40").contains("\"total\": 20.0");
    }

    @Test
    void domainErrorsBecomeHttpStatuses() {
        assertThat(http.get("/todos/999").status()).isEqualTo(404);
        assertThat(http.as(Tokens.admin()).post("/users", "{\"name\":\"x\",\"email\":\"no-at-sign\"}").status()).isEqualTo(400);
        assertThat(http.get("/nowhere").status()).isEqualTo(404);
    }

    /** Future.resultNow() needs Java 19; this suite also runs on 17. */
    private static Http.Reply result(java.util.concurrent.Future<Http.Reply> future) {
        try {
            return future.get();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private static String idOf(String json) {
        return json.replaceAll(".*\"id\": (\\d+).*", "$1");
    }
}
