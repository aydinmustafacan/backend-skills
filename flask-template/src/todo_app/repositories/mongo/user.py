"""MongoDB repository for users."""

from __future__ import annotations

from pymongo.collection import Collection
from pymongo.errors import DuplicateKeyError

from todo_app.domain.errors import EmailAlreadyRegisteredError
from todo_app.domain.user import User
from todo_app.repositories.mongo.base import Document, MongoRepository


class MongoUserRepository(MongoRepository[User]):
    def __init__(self, collection: Collection[Document]) -> None:
        super().__init__(collection, User)

    def save(self, entity: User) -> User:
        try:
            return super().save(entity)
        except DuplicateKeyError as error:
            raise EmailAlreadyRegisteredError(entity.email) from error

    def get_by_email(self, email: str) -> User | None:
        document = self._collection.find_one({"email": email})
        return None if document is None else self._to_entity(document)
