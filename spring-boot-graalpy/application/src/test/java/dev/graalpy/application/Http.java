package dev.graalpy.application;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

/** Tiny HTTP client for the tests: every call goes through Tomcat, Spring Security, Spring and the Python pool. */
record Http(int port, String token) {
    private static final HttpClient CLIENT = HttpClient.newHttpClient();

    /** Anonymous: no Authorization header. */
    Http(int port) { this(port, null); }

    record Reply(int status, String body) {}

    /** The same client, calling with this bearer token (null: anonymous). */
    Http as(String bearer) { return new Http(port, bearer); }

    Reply get(String path) { return send("GET", path, null); }

    Reply post(String path, String json) { return send("POST", path, json); }

    Reply send(String method, String path, String json) { return raw(method, "/api" + path, json); }

    /** A path outside /api. */
    Reply raw(String method, String path, String json) {
        var request = HttpRequest.newBuilder(URI.create("http://localhost:" + port + path))
                .header("Content-Type", "application/json")
                .method(method, json == null ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofString(json));
        if (token != null) request.header("Authorization", "Bearer " + token);
        try {
            HttpResponse<String> response = CLIENT.send(request.build(), HttpResponse.BodyHandlers.ofString());
            return new Reply(response.statusCode(), response.body());
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }
}
