"""User domain entity."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Self

from todo_app.domain.entity import Entity, new_id, utc_now


def normalize_email(email: str) -> str:
    """Canonical form used for storage and lookup, so one address is one account."""
    return email.strip().lower()


@dataclass(frozen=True, kw_only=True)
class User(Entity):
    email: str
    password_hash: str = field(repr=False)

    @classmethod
    def create(cls, *, email: str, password_hash: str) -> Self:
        now = utc_now()
        return cls(
            id=new_id(),
            email=normalize_email(email),
            password_hash=password_hash,
            created_at=now,
            updated_at=now,
        )
