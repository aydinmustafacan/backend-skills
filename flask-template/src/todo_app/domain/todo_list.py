"""To-do list domain entity."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Self

from todo_app.domain.entity import Entity, new_id, utc_now


@dataclass(frozen=True, kw_only=True)
class TodoList(Entity):
    owner_id: str
    name: str

    @classmethod
    def create(cls, *, owner_id: str, name: str) -> Self:
        now = utc_now()
        return cls(id=new_id(), owner_id=owner_id, name=name, created_at=now, updated_at=now)
