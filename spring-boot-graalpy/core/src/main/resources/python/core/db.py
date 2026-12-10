"""Repositories: map dataclass entities to documents in the injected DocumentStore.

Entities are dataclasses with an `id` field (None until saved, stored as `_id`). An entity that also has a
`version` field gets optimistic locking: a save only succeeds if nobody saved it since it was read, otherwise
ConcurrentModificationError; wrap the service method in @retry_on_conflict to re-read and try again.
"""
import dataclasses
import functools
import random
import time
import types
import typing
from typing import Any, Generic, TypeVar

from core.errors import ConcurrentModificationError, DuplicateKeyError, NotFoundError
from core.store import DocumentStore

E = TypeVar("E")


class Repository(Generic[E]):
    """CRUD over one collection. Subclass as `class TodoRepository(Repository[Todo])`, set `collection`,
    and add queries built on find_all."""
    collection: str = ""
    entity: type = None  # taken from Repository[X]

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        for base in getattr(cls, "__orig_bases__", ()):
            if typing.get_origin(base) is Repository:
                (cls.entity,) = typing.get_args(base)

    def __init__(self, store: DocumentStore):
        if not self.collection or self.entity is None:
            raise TypeError(f"{type(self).__qualname__} must set `collection` and subclass Repository[Entity]")
        self._store = store
        self._versioned = any(f.name == "version" for f in dataclasses.fields(self.entity))

    def save(self, entity: E) -> E:
        document = to_document(entity)
        if entity.id is None:
            entity.id = document["_id"] = self._store.next_id(self.collection)
            try:
                self._store.insert(self.collection, document)
            except DuplicateKeyError:
                entity.id = None
                raise
        elif self._versioned:
            document["version"] = entity.version + 1
            if not self._store.replace(self.collection, {"_id": entity.id, "version": entity.version}, document):
                raise ConcurrentModificationError(
                    f"{self.entity.__name__} {entity.id} was changed concurrently, try again")
            entity.version += 1
        elif not self._store.replace(self.collection, {"_id": entity.id}, document):
            raise NotFoundError.of(self.entity.__name__.lower(), entity.id)
        return entity

    def find(self, entity_id: int) -> E | None:
        return next(iter(self.find_all(_id=entity_id)), None)

    def find_all(self, **criteria) -> list[E]:
        """All entities whose fields equal every criterion, ordered by id."""
        criteria = {"_id" if k == "id" else k: v for k, v in criteria.items()}
        return [from_document(self.entity, d) for d in self._store.find(self.collection, criteria)]

    def delete(self, entity_id: int) -> bool:
        return self._store.delete(self.collection, {"_id": entity_id})


def retry_on_conflict(attempts: int = 20, base_delay: float = 0.002, max_delay: float = 0.1):
    """Re-run a read-modify-write service method when a versioned save lost a race.

    Waits a random, exponentially growing delay between attempts so writers that collided do not collide
    again in lockstep. Only safe for methods that re-read what they modify (every attempt starts over).
    The budget (20 attempts, waits capped at 100 ms: under ~2 s in the worst case) keeps a request from losing
    every round when many writers hit one entity on a small machine, e.g. a 2-CPU CI runner."""
    def decorate(method):
        @functools.wraps(method)
        def wrapper(*args, **kwargs):
            for attempt in range(attempts):
                try:
                    return method(*args, **kwargs)
                except ConcurrentModificationError:
                    if attempt == attempts - 1:
                        raise
                    time.sleep(random.uniform(0, min(max_delay, base_delay * 2 ** attempt)))
        return wrapper
    return decorate


def to_document(entity: Any) -> dict:
    document = dataclasses.asdict(entity)
    document["_id"] = document.pop("id")
    return document


def from_document(cls: type[E], document: dict) -> E:
    document = dict(document)
    document["id"] = document.pop("_id")
    return _decode(cls, document)


def _decode(hint: Any, value: Any) -> Any:
    """Rebuild typed values (nested dataclasses, lists, floats stored as ints) from JSON-shaped data."""
    if value is None:
        return None
    if dataclasses.is_dataclass(hint):
        hints = typing.get_type_hints(hint)
        return hint(**{f.name: _decode(hints[f.name], value[f.name])
                       for f in dataclasses.fields(hint) if f.name in value})
    origin = typing.get_origin(hint)
    if origin is list:
        (item,) = typing.get_args(hint)
        return [_decode(item, v) for v in value]
    if origin in (typing.Union, types.UnionType):
        options = [a for a in typing.get_args(hint) if a is not type(None)]
        return _decode(options[0], value) if len(options) == 1 else value
    if hint in (int, float):
        return hint(value)
    return value
