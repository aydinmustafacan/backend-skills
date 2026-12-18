from abc import ABC, abstractmethod

from app.security.auth.model import RefreshToken


class RefreshTokenRepository(ABC):
    @abstractmethod
    async def insert(self, token: RefreshToken) -> None: ...

    @abstractmethod
    async def find_by_hash(self, token_hash: str) -> RefreshToken | None: ...

    @abstractmethod
    async def mark_used(self, token_id: str) -> bool:
        """Atomically mark an unused token used. False if it was already used (a compare-and-set)."""

    @abstractmethod
    async def revoke_family(self, family_id: str) -> None: ...
