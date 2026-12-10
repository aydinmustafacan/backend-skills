from dataclasses import dataclass, field
from typing import Any

from core import ForbiddenError, Request, UnauthorizedError


@dataclass(frozen=True)
class Principal:
    """The authenticated caller, built from claims Java verified. `internal` marks the warm-up caller, which
    only Python can create; no token can produce it."""
    subject: str
    scopes: frozenset[str] = frozenset()
    roles: frozenset[str] = frozenset()
    user_id: int | None = None          # from the user-id claim when it is an integer; owns todos, baskets...
    admin: bool = False
    claims: dict[str, Any] = field(default_factory=dict, compare=False, repr=False)
    internal: bool = False

    @staticmethod
    def of(request: Request) -> "Principal":
        """The caller of this request; UnauthorizedError if there is none (only possible on @public routes)."""
        if not isinstance(request.principal, Principal):
            raise UnauthorizedError("authentication required")
        return request.principal

    def require_owner(self, owner_id: int) -> None:
        """403 unless the caller is `owner_id` or an admin."""
        if not (self.admin or (self.user_id is not None and self.user_id == owner_id)):
            raise ForbiddenError("you can only access your own resources")

    def owner_scope(self, requested: int | None = None) -> int | None:
        """The owner a query may cover: admins get what they asked for (None = everyone), users only themselves."""
        if self.admin:
            return requested
        if self.user_id is None:
            raise ForbiddenError("the token does not identify a user")
        if requested is not None and requested != self.user_id:
            raise ForbiddenError("you can only access your own resources")
        return self.user_id
