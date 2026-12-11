"""To-do item domain entity."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Self

from todo_app.domain.entity import Entity, new_id, utc_now


@dataclass(frozen=True, kw_only=True)
class TodoItem(Entity):
    list_id: str
    title: str
    description: str | None = None
    completed: bool = False

    @classmethod
    def create(cls, *, list_id: str, title: str, description: str | None = None) -> Self:
        now = utc_now()
        return cls(
            id=new_id(),
            list_id=list_id,
            title=title,
            description=description,
            created_at=now,
            updated_at=now,
        )
