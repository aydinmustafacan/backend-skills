from copy import deepcopy

from app.security.auth.model import RefreshToken
from app.security.auth.repository import RefreshTokenRepository


class InMemoryRefreshTokenRepository(RefreshTokenRepository):
    def __init__(self) -> None:
        self._tokens: dict[str, RefreshToken] = {}

    async def insert(self, token: RefreshToken) -> None:
        self._tokens[token.id] = deepcopy(token)

    async def find_by_hash(self, token_hash: str) -> RefreshToken | None:
        found = next((t for t in self._tokens.values() if t.token_hash == token_hash), None)
        return deepcopy(found)

    async def mark_used(self, token_id: str) -> bool:
        token = self._tokens.get(token_id)
        if token is None or token.used:
            return False
        token.used = True
        return True

    async def revoke_family(self, family_id: str) -> None:
        for token in self._tokens.values():
            if token.family_id == family_id:
                token.revoked = True
