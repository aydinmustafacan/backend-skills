"""MongoDB repository for to-do items."""

from __future__ import annotations

from pymongo.collection import Collection

from todo_app.domain.todo_item import TodoItem
from todo_app.repositories.mongo.base import Document, MongoRepository


class MongoTodoItemRepository(MongoRepository[TodoItem]):
    def __init__(self, collection: Collection[Document]) -> None:
        super().__init__(collection, TodoItem)

    def list_by_todo_list(self, list_id: str, *, limit: int, offset: int) -> list[TodoItem]:
        return self._fetch_page({"list_id": list_id}, limit=limit, offset=offset)
