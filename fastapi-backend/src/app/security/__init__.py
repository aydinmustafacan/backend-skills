"""Authentication (JWT access tokens, rotating refresh tokens) and the route guard.

Feature modules use ``app.security.guard``: ``CurrentPrincipal`` / ``AdminPrincipal`` on endpoints,
``@public`` for the few routes anyone may call. ``ensure_secured`` stops the boot if a route is neither.
"""
