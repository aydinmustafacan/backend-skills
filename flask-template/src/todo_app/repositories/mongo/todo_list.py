"""MongoDB repository for to-do lists."""

from __future__ import annotations

from pymongo.collection import Collection

from todo_app.domain.todo_list import TodoList
from todo_app.repositories.mongo.base import Document, MongoRepository


class MongoTodoListRepository(MongoRepository[TodoList]):
    def __init__(
        self, collection: Collection[Document], items_collection: Collection[Document]
    ) -> None:
        super().__init__(collection, TodoList)
        self._items_collection = items_collection

    def get_owned(self, list_id: str, owner_id: str) -> TodoList | None:
        document = self._collection.find_one({"_id": list_id, "owner_id": owner_id})
        return None if document is None else self._to_entity(document)

    def list_by_owner(self, owner_id: str, *, limit: int, offset: int) -> list[TodoList]:
        return self._fetch_page({"owner_id": owner_id}, limit=limit, offset=offset)

    def delete(self, entity_id: str) -> bool:
        # There is no cascade or cross-collection atomicity here. Removing items first
        # means a crash midway leaves an empty list, never orphaned items.
        self._items_collection.delete_many({"list_id": entity_id})
        return super().delete(entity_id)
