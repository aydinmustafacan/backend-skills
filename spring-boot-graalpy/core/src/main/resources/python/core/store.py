"""The persistence port repositories talk to, and its two implementations.

Documents are JSON-shaped dicts keyed by `_id`; filters are equality matches on top-level fields.

- InMemoryStore: a dict of collections. For tests, warm-up and running without a database. Its data lives in
  one Python context, so it must not be shared by a pool of contexts.
- HostDocumentStore: forwards to the Java dev.graalpy.core.DocumentStore (MongoDB in the app), which every
  context in the pool shares.
"""
import copy
import json
from abc import ABC, abstractmethod

from core.errors import DuplicateKeyError


class DocumentStore(ABC):
    @abstractmethod
    def find(self, collection: str, filter: dict) -> list[dict]:
        """Matching documents, ordered by _id."""

    @abstractmethod
    def next_id(self, collection: str) -> int: ...

    @abstractmethod
    def insert(self, collection: str, document: dict) -> None:
        """Raises DuplicateKeyError if a unique index rejects it."""

    @abstractmethod
    def replace(self, collection: str, filter: dict, document: dict) -> bool:
        """Replace the document matching `filter`; False if none matched. Raises DuplicateKeyError."""

    @abstractmethod
    def delete(self, collection: str, filter: dict) -> bool: ...

    @abstractmethod
    def ensure_index(self, collection: str, keys: dict, unique: bool = False, partial: dict | None = None) -> None:
        """Idempotent. `partial`: only documents matching it are indexed (e.g. one *open* basket per owner)."""


def _matches(document: dict, filter: dict) -> bool:
    return all(document.get(k) == v for k, v in filter.items())


class InMemoryStore(DocumentStore):
    def __init__(self):
        self._collections: dict[str, dict] = {}
        self._sequences: dict[str, int] = {}
        self._unique: dict[str, list[tuple[tuple[str, ...], dict]]] = {}

    def find(self, collection, filter):
        rows = self._collections.get(collection, {})
        return [copy.deepcopy(d) for _, d in sorted(rows.items()) if _matches(d, filter)]

    def next_id(self, collection):
        self._sequences[collection] = self._sequences.get(collection, 0) + 1
        return self._sequences[collection]

    def insert(self, collection, document):
        rows = self._collections.setdefault(collection, {})
        if document["_id"] in rows:
            raise DuplicateKeyError(f"duplicate _id in {collection}")
        self._check_unique(collection, document)
        rows[document["_id"]] = copy.deepcopy(document)

    def replace(self, collection, filter, document):
        rows = self._collections.get(collection, {})
        current = next((d for d in rows.values() if _matches(d, filter)), None)
        if current is None:
            return False
        document = {**copy.deepcopy(document), "_id": current["_id"]}
        self._check_unique(collection, document)
        rows[current["_id"]] = document
        return True

    def delete(self, collection, filter):
        rows = self._collections.get(collection, {})
        match = next((i for i, d in rows.items() if _matches(d, filter)), None)
        return match is not None and rows.pop(match) is not None

    def ensure_index(self, collection, keys, unique=False, partial=None):
        if unique and (tuple(keys), partial or {}) not in self._unique.setdefault(collection, []):
            self._unique[collection].append((tuple(keys), partial or {}))

    def _check_unique(self, collection, document):
        for fields, partial in self._unique.get(collection, ()):
            if not _matches(document, partial):
                continue
            key = {f: document.get(f) for f in fields}
            for other in self._collections.get(collection, {}).values():
                if other["_id"] != document["_id"] and _matches(other, partial) and _matches(other, key):
                    raise DuplicateKeyError(f"duplicate {', '.join(fields)} in {collection}")


class HostDocumentStore(DocumentStore):
    """Adapter from this port to the Java DocumentStore: JSON strings across, status strings back."""

    def __init__(self, host):
        self._host = host

    def find(self, collection, filter):
        return json.loads(str(self._host.find(collection, json.dumps(filter))))

    def next_id(self, collection):
        return int(self._host.nextId(collection))

    def insert(self, collection, document):
        self._check(str(self._host.insert(collection, json.dumps(document))), collection)

    def replace(self, collection, filter, document):
        return self._check(str(self._host.replace(collection, json.dumps(filter), json.dumps(document))), collection)

    def delete(self, collection, filter):
        return bool(self._host.delete(collection, json.dumps(filter)))

    def ensure_index(self, collection, keys, unique=False, partial=None):
        options = {"unique": unique, **({"partial": partial} if partial else {})}
        self._host.ensureIndex(collection, json.dumps(keys), json.dumps(options))

    @staticmethod
    def _check(status: str, collection: str) -> bool:
        if status == "duplicate":
            raise DuplicateKeyError(f"duplicate key in {collection}")
        return status == "ok"
