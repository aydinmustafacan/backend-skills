"""MongoDB repository for refresh tokens."""

from __future__ import annotations

from datetime import datetime

from pymongo.collection import Collection

from todo_app.domain.refresh_token import RefreshToken
from todo_app.repositories.mongo.base import Document, MongoRepository


class MongoRefreshTokenRepository(MongoRepository[RefreshToken]):
    def __init__(self, collection: Collection[Document]) -> None:
        super().__init__(collection, RefreshToken)

    def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        document = self._collection.find_one({"token_hash": token_hash})
        return None if document is None else self._to_entity(document)

    def revoke(self, token_id: str, *, revoked_at: datetime) -> bool:
        result = self._collection.update_one(
            {"_id": token_id, "revoked_at": None},
            {"$set": {"revoked_at": revoked_at, "updated_at": revoked_at}},
        )
        return result.modified_count == 1

    def revoke_family(self, family_id: str, *, revoked_at: datetime) -> None:
        self._collection.update_many(
            {"family_id": family_id, "revoked_at": None},
            {"$set": {"revoked_at": revoked_at, "updated_at": revoked_at}},
        )

    def delete_expired(self, *, before: datetime) -> int:
        return self._collection.delete_many({"expires_at": {"$lt": before}}).deleted_count
