"""Shared MongoDB repository behavior and document types."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from pymongo import ASCENDING
from pymongo.collection import Collection

from todo_app.domain.entity import Entity

type Document = dict[str, Any]

PAGE_ORDER = [("created_at", ASCENDING), ("_id", ASCENDING)]


class MongoRepository[T: Entity]:
    """CRUD for an entity stored as one document, with `_id` holding the entity's id."""

    def __init__(self, collection: Collection[Document], entity_type: type[T]) -> None:
        self._collection = collection
        self._entity_type = entity_type

    def save(self, entity: T) -> T:
        self._collection.insert_one(self._to_document(entity))
        return entity

    def get(self, entity_id: str) -> T | None:
        document = self._collection.find_one({"_id": entity_id})
        return None if document is None else self._to_entity(document)

    def update(self, entity: T) -> T | None:
        result = self._collection.replace_one({"_id": entity.id}, self._to_document(entity))
        return entity if result.matched_count == 1 else None

    def delete(self, entity_id: str) -> bool:
        return self._collection.delete_one({"_id": entity_id}).deleted_count == 1

    def _fetch_page(self, query: Document, *, limit: int, offset: int) -> list[T]:
        cursor = self._collection.find(query).sort(PAGE_ORDER).skip(offset).limit(limit)
        return [self._to_entity(document) for document in cursor]

    def _to_document(self, entity: T) -> Document:
        document = asdict(entity)
        document["_id"] = document.pop("id")
        return document

    def _to_entity(self, document: Document) -> T:
        fields = dict(document)
        fields["id"] = fields.pop("_id")
        return self._entity_type(**fields)
