"""Authorization for the Python app. Java (Spring Security) has already validated the JWT; this decides what the
caller may do. Routes are deny-by-default: a route without @public needs an authenticated caller.

    from security import Principal, public, requires

    class ItemController(Controller):
        @public                                       # no token needed (Java lets anonymous callers through)
        @get()
        def list_items(self, request): ...

        @requires(scopes=("shopping:write",), roles=("admin",))
        @post()
        def create(self, request): ...

        @requires(scopes=("shopping:read",))
        @get("/{owner_id}")
        def basket(self, request):
            Principal.of(request).require_owner(request.int_param("owner_id"))   # 403 unless own or admin
"""
from security.decorators import public, requires
from security.principal import Principal

__all__ = ["Principal", "public", "requires"]
