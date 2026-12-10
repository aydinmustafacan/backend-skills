package dev.graalpy.application;

import com.mongodb.client.MongoClient;
import dev.graalpy.core.DocumentStore;
import dev.graalpy.core.PythonRuntime;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;

import java.time.Duration;

@SpringBootApplication
public class Application {
    public static void main(String[] args) { SpringApplication.run(Application.class, args); }

    /** python.store=mongo (default): data in MongoDB, through Spring Boot's auto-configured MongoClient. */
    @Bean
    @ConditionalOnProperty(name = "python.store", havingValue = "mongo", matchIfMissing = true)
    DocumentStore mongoDocumentStore(MongoClient client, @Value("${python.mongodb.database}") String database) {
        return new MongoDocumentStore(client, database);
    }

    /**
     * Boots and warms up the Python contexts while Spring builds its beans, i.e. before Tomcat takes traffic.
     * python.store=memory leaves no DocumentStore bean: the app then keeps its data in a Python dict.
     */
    @Bean(destroyMethod = "close")
    PythonRuntime pythonRuntime(@Value("${python.pool.size:4}") int poolSize,
                                @Value("${python.pool.borrow-timeout:5s}") Duration borrowTimeout,
                                @Value("${python.warmup.rounds:30}") int warmupRounds,
                                ObjectProvider<DocumentStore> store, Environment environment) {
        return new PythonRuntime(poolSize, borrowTimeout, warmupRounds, store.getIfAvailable(),
                new EnvironmentSettings(environment));
    }
}
