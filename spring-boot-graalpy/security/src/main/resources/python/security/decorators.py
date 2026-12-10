"""Route annotations read by JwtRoutePolicy. They only mark the function, so they stack with @get/@post in any
order. Without either, a route needs an authenticated caller and nothing more."""


def public(handler):
    """Anyone may call this route, with or without a token (a token that is sent must still be valid)."""
    handler.__public__ = True
    return handler


def requires(scopes: tuple[str, ...] = (), roles: tuple[str, ...] = ()):
    """The caller needs ALL of `scopes` (what the client was granted) and ANY of `roles` (who the user is)."""
    if isinstance(scopes, str) or isinstance(roles, str):
        raise TypeError("requires() takes tuples: requires(scopes=('x:read',))")

    def decorate(handler):
        handler.__requires__ = (frozenset(scopes), frozenset(roles))
        return handler
    return decorate
