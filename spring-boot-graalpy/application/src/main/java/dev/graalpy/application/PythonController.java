package dev.graalpy.application;

import dev.graalpy.core.PythonRuntime;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** Forwards every /api/** request to the Python router; routes are declared in the Python controllers. */
@RestController
class PythonController {
    private static final String PREFIX = "/api";
    private final PythonRuntime python;

    PythonController(PythonRuntime python) { this.python = python; }

    @RequestMapping(PREFIX + "/**")
    ResponseEntity<String> forward(HttpServletRequest request, @RequestBody(required = false) String body) {
        String path = request.getRequestURI().substring(request.getContextPath().length() + PREFIX.length());
        // Set by the security module once the JWT is verified; Python authorizes with it.
        var principal = (String) request.getAttribute(PythonRuntime.PRINCIPAL_ATTRIBUTE);
        var response = python.handle(request.getMethod(), path, request.getQueryString(), body, principal);
        return ResponseEntity.status(response.status()).contentType(MediaType.APPLICATION_JSON).body(response.body());
    }

    @ExceptionHandler(PythonRuntime.BusyException.class)
    ResponseEntity<String> busy(PythonRuntime.BusyException e) {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).contentType(MediaType.APPLICATION_JSON)
                .body("{\"error\": \"" + e.getMessage() + "\"}");
    }
}
