package dev.graalpy.security;

import dev.graalpy.core.PythonRuntime;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.autoconfigure.AutoConfiguration;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.autoconfigure.condition.ConditionalOnWebApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtIssuerValidator;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.AuthorizationFilter;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.security.web.util.matcher.OrRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.List;

/**
 * Spring Security in front of the Python app: <b>Java authenticates, Python authorizes.</b>
 *
 * <p>Three stateless filter chains, the first two validating the bearer JWT (signature, {@code exp}/{@code nbf},
 * and {@code iss}/{@code aud} when configured) with Spring Boot's {@link JwtDecoder}:
 * <ol>
 *   <li>the routes Python declares {@code @public}: anonymous callers pass, but a token that <i>is</i> sent must
 *       be valid (a bad token is a 401, never silently ignored);</li>
 *   <li>every other {@code /api/**} route: a valid token is required, otherwise 401 before Python runs;</li>
 *   <li>everything else: denied.</li>
 * </ol>
 * After validation the token's claims are handed to Python ({@link PythonRuntime#PRINCIPAL_ATTRIBUTE}), where
 * {@code security.JwtRoutePolicy} checks scopes, roles and ownership, and denies any non-public route that
 * somehow arrives without an identity.
 *
 * <p>Configure the token issuer with the standard Spring Boot properties: usually
 * {@code spring.security.oauth2.resourceserver.jwt.issuer-uri} (keys discovered from the issuer, {@code iss} checked)
 * plus {@code audiences}. With a fixed key ({@code public-key-location} or {@code jwk-set-uri}) set
 * {@code security.jwt.issuer} to have {@code iss} checked too. Without any of them the app still starts and its
 * public routes work, but it fails closed: every token is rejected, so protected routes are 401.
 */
@AutoConfiguration(beforeName = {
        "org.springframework.boot.security.autoconfigure.web.servlet.ServletWebSecurityAutoConfiguration",
        "org.springframework.boot.security.oauth2.server.resource.autoconfigure.web.OAuth2ResourceServerWebSecurityAutoConfiguration"})
@ConditionalOnWebApplication(type = ConditionalOnWebApplication.Type.SERVLET)
public class PythonSecurityAutoConfiguration {
    private static final Logger log = LoggerFactory.getLogger(PythonSecurityAutoConfiguration.class);

    private JwtDecoder decoder; // resolved once, shared by both token-validating chains

    /**
     * Checks {@code iss} when the key is configured directly (with issuer-uri, Boot already does). Spring Boot adds
     * every {@code OAuth2TokenValidator<Jwt>} bean to the decoder it builds.
     */
    @Bean
    @ConditionalOnProperty("security.jwt.issuer")
    OAuth2TokenValidator<Jwt> pythonJwtIssuerValidator(@Value("${security.jwt.issuer}") String issuer) {
        return new JwtIssuerValidator(issuer);
    }

    /** 1. Routes Python marked @public: anonymous allowed, a presented token must still be valid. */
    @Bean
    @Order(1)
    SecurityFilterChain pythonPublicRoutes(HttpSecurity http, PythonRuntime python, ObjectProvider<JwtDecoder> decoders)
            throws Exception {
        return stateless(http.securityMatcher(publicRoutes(python.publicRoutes())), decoder(decoders))
                .authorizeHttpRequests(requests -> requests.anyRequest().permitAll())
                .build();
    }

    /** 2. Every other Python route: a valid JWT is required. */
    @Bean
    @Order(2)
    SecurityFilterChain pythonApi(HttpSecurity http, ObjectProvider<JwtDecoder> decoders) throws Exception {
        return stateless(http.securityMatcher("/api/**"), decoder(decoders))
                .authorizeHttpRequests(requests -> requests.anyRequest().authenticated())
                .build();
    }

    /** 3. Nothing else is served. */
    @Bean
    @Order(3)
    SecurityFilterChain denyEverythingElse(HttpSecurity http) throws Exception {
        return http.csrf(csrf -> csrf.disable())
                .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(requests -> requests.anyRequest().denyAll())
                .build();
    }

    private static HttpSecurity stateless(HttpSecurity http, JwtDecoder decoder) {
        return http.csrf(csrf -> csrf.disable()) // bearer tokens, no cookies: nothing for CSRF to ride on
                .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .requestCache(cache -> cache.disable())
                .oauth2ResourceServer(server -> server.jwt(jwt -> jwt.decoder(decoder)))
                .addFilterAfter(new VerifiedClaimsFilter(), AuthorizationFilter.class);
    }

    private static RequestMatcher publicRoutes(List<PythonRuntime.Route> routes) {
        if (routes.isEmpty()) return request -> false;
        var matchers = PathPatternRequestMatcher.withDefaults();
        return new OrRequestMatcher(routes.stream()
                .map(r -> (RequestMatcher) matchers.matcher(HttpMethod.valueOf(r.method()), "/api" + r.path()))
                .toList());
    }

    /** Spring Boot's decoder (from spring.security.oauth2.resourceserver.jwt.*), or one that rejects everything. */
    private synchronized JwtDecoder decoder(ObjectProvider<JwtDecoder> decoders) {
        if (decoder != null) return decoder;
        return decoder = decoders.getIfAvailable(() -> {
            log.warn("No JWT issuer configured (spring.security.oauth2.resourceserver.jwt.issuer-uri, jwk-set-uri or "
                    + "public-key-location): every token is rejected, only public routes are reachable.");
            return token -> {
                throw new BadJwtException("no JWT issuer is configured");
            };
        });
    }

    /**
     * Hands the verified claims to Python: the token's payload, exactly as it was signed. Runs last, so only for
     * requests Spring Security let through; anonymous requests get no attribute.
     */
    static final class VerifiedClaimsFilter extends OncePerRequestFilter {
        @Override
        protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
                throws ServletException, IOException {
            if (SecurityContextHolder.getContext().getAuthentication() instanceof JwtAuthenticationToken jwt) {
                String payload = jwt.getToken().getTokenValue().split("\\.")[1];
                request.setAttribute(PythonRuntime.PRINCIPAL_ATTRIBUTE,
                        new String(Base64.getUrlDecoder().decode(payload), StandardCharsets.UTF_8));
            }
            chain.doFilter(request, response);
        }
    }
}
